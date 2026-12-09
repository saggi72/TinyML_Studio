# PHASE 02 — M04 IMPORT ENGINE

**Date:** 2026-12-08
**Scope:** Import Engine Foundation (M04)
**Status:** Implemented — production format readers are M05

---

## 1. Overview

The import engine turns source files into persisted datasets and immutable versions. It is
format-independent: concrete readers are adapters registered in a registry. M04 ships the
framework plus a TEST_ONLY reader; M05 adds production readers (CSV, Excel, JSON, Parquet,
NPY, image, CAN/BLF, MDF).

```
ImportService ──> ImportPipeline ──> FormatDetector
      │                 │                 │
      │                 ├──> ReaderAdapterRegistry ──> DataReader (adapter)
      │                 ├──> StagingManager (filesystem)
      │                 ├──> DatasetRepository (SQLite)
      │                 └──> DatasetStorage (final artifacts)
      └──> TaskManager (QThreadPool) + EventBus
```

## 2. Layers

| Layer | Files | Responsibility |
|---|---|---|
| Domain | `domain/importing/{status,request,result,job,reader,detection,registry}.py` | Models, state machine, ports |
| Application | `application/importing/{pipeline,import_service}.py` | Orchestration, stages |
| Infrastructure | `infrastructure/importing/{format_detector,staging,test_reader}.py` | Detection, staging, TEST_ONLY reader |

Domain has no PyQt6, SQLAlchemy or Pandas dependency.

## 3. Public API (ImportService)

| Method | Purpose |
|---|---|
| `inspect_import(request)` | Detect formats without importing |
| `preview_import(request, max_rows=10)` | Preview through resolved readers |
| `submit_import(request, project_path)` | Create job and run on the task manager |
| `get_import_status(import_id)` | Return the `ImportJob` |
| `get_import_result(import_id)` | Return the `ImportResult` when finished |
| `cancel_import(import_id)` | Request cooperative cancellation |
| `inspect_recovery(project_path)` | List recovery records and leftover staging |
| `discard_recovery(project_path, import_id)` | Remove a recovery record and staging |

## 4. Pipeline Stages

`REQUEST_VALIDATION → SOURCE_INSPECTION → FORMAT_DETECTION → ADAPTER_RESOLUTION →
DATASET_PREPARATION → IMPORT_EXECUTION → ARTIFACT_VERIFICATION → METADATA_COMMIT →
STORAGE_FINALIZATION → COMPLETION`

Each stage records start/finish timestamps and errors (`StageRecord`), advances the job
status through the state machine, and reports progress.

## 5. Staging and Finalization

1. Workspace: `<project>/datasets/.staging/<import_id>/artifacts/`.
2. Source files are copied (never moved) into staging; readers are exercised first.
3. Checksums are computed and verified.
4. Dataset row is created (or reused); version row is persisted (not yet current).
5. Artifacts are moved into `<project>/datasets/<dataset_id>/versions/vNNNN/source/`.
6. `set_current_version` finalizes the version.
7. Staging is removed; job becomes COMPLETED.

Failures before finalization leave a recovery record in
`<project>/datasets/.recovery/<import_id>.json`. Cleanup always completes **before** the
job becomes terminal, so observers never see FAILED while staging still exists.

## 6. Task Manager Integration

`submit_import` calls `TaskManager.submit("dataset_import", ...)`. The task body runs the
pipeline with `TaskContext.check_cancelled` as the cancellation checkpoint. No new thread
pool is created.

## 7. Event Bus Integration

| Event | When |
|---|---|
| `dataset.import.requested` | Job submitted |
| `dataset.import.started` | Task body begins |
| `dataset.import.stage_changed` | Each stage begins (includes progress) |
| `dataset.import.completed` | After persistence and storage finalization |
| `dataset.import.failed` | After cleanup and recovery record |
| `dataset.import.cancel_requested` | Cancellation accepted |
| `dataset.import.cancelled` | After cleanup |
| `dataset.import.recovery_required` | Metadata committed but finalization failed |

Payloads always include `import_id`, `job_id`, `project_id`. No source content is emitted.

## 8. Error Handling

`ImportErrorBase` and subclasses (`ImportRequestError`, `SourceFileError`,
`FormatDetectionError`, `UnsupportedFormatError`, `AdapterNotFoundError`,
`AdapterDependencyError`, `ImportExecutionError`, `ImportCancelledError`,
`ImportStorageError`, `ImportPersistenceError`, `ImportRecoveryError`) all derive from
`TinyMLException` and carry a code plus context.

## 9. Known Limitations

- No production readers (M05).
- SQLite and filesystem are not one atomic transaction; recovery is explicit.
- Cancellation during COMMITTING is not honoured (documented policy).
- `ImportService` keeps jobs/results in memory; restart persistence of job state is not
  implemented (dataset/version persistence is).
