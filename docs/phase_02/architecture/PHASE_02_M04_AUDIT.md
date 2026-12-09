# PHASE 02 — M04 REPOSITORY AUDIT (Import Engine Foundation)

**Date:** 2026-12-08
**Scope:** M04 Import Engine Foundation
**Status:** Audit complete — implementation may proceed

---

## 1. Verified Existing Components

| Component | Location | Verified |
|---|---|---|
| `Dataset`, `DatasetVersion`, `DatasetSchema`, `DatasetMetadata`, `DatasetFileReference`, `DatasetStatistics` | `domain/dataset/` | ✔ M01 complete |
| `DatasetRepository` ABC + `SqliteDatasetRepository` | `domain/dataset/repository.py`, `infrastructure/repositories/dataset_repository.py` | ✔ M02 complete |
| `DatasetStorage` (artifacts, checksums, path safety) | `infrastructure/storage/dataset_storage.py` | ✔ M03 complete |
| Migration runner (schema v2) | `infrastructure/database/migrations.py` | ✔ |
| `TaskManager` / `TaskContext` (QThreadPool, cooperative cancel, progress) | `core/tasks/` | ✔ |
| `EventBus` + `EventType` | `core/events/` | ✔ |
| `ProjectManager` (`current_project`) | `application/project/project_manager.py` | ✔ |
| `TinyMLException` hierarchy | `core/exceptions.py` | ✔ |
| `ServiceRegistry` + `bootstrap()` | `core/` | ✔ |
| `atomic_write_json` / `atomic_write_text` | `infrastructure/storage/atomic_file.py` | ✔ |
| Architecture tests (layer rules) | `tests/architecture/test_layers.py` | ✔ |

## 2. Reusable Interfaces (no duplication)

| Need | Reuse |
|---|---|
| Background execution | `TaskManager.submit()` + `TaskContext` |
| Cancellation | `TaskContext.check_cancelled()` (cooperative) |
| Progress | `TaskContext.report_progress()` + `EventBus` |
| Dataset persistence | `DatasetRepository` |
| Artifact storage | `DatasetStorage.store_artifact()` / `verify_artifact()` |
| Project resolution | `ProjectManager.current_project` |
| Errors | `TinyMLException` subclasses |
| DI | `ServiceRegistry` |
| Atomic writes | `atomic_write_json` |

## 3. Required Extensions

| Extension | Reason |
|---|---|
| `core/exceptions.py` — import exception family | Prompt requires specific import errors |
| `core/events/event_types.py` — `dataset.import.*` events | Prompt requires import lifecycle events |
| `core/bootstrap.py` — register detector, registry, ImportService | Application integration |

## 4. New Components (M04)

| Layer | File | Purpose |
|---|---|---|
| Domain | `domain/importing/status.py` | `ImportStatus`, transitions, `ImportStage`, `StageRecord` |
| Domain | `domain/importing/request.py` | `ImportRequest` |
| Domain | `domain/importing/result.py` | `ImportResult`, `RecoveryRecord` |
| Domain | `domain/importing/job.py` | `ImportJob` (state machine, monotonic progress) |
| Domain | `domain/importing/reader.py` | `DataReader` port + typed request/result objects |
| Domain | `domain/importing/detection.py` | `DetectionCategory`, `FormatDetectionResult`, `FormatDetectorPort` |
| Domain | `domain/importing/registry.py` | `ReaderAdapterRegistry`, `AdapterStatus`, `AdapterInfo` |
| Application | `application/importing/pipeline.py` | `ImportPipeline` (10 stages) |
| Application | `application/importing/import_service.py` | `ImportService` (public API) |
| Infrastructure | `infrastructure/importing/format_detector.py` | `FileFormatDetector` |
| Infrastructure | `infrastructure/importing/staging.py` | `StagingManager` |
| Infrastructure | `infrastructure/importing/test_reader.py` | `TestOnlyReader` (TEST_ONLY, never registered in bootstrap) |

## 5. Compatibility Risks

| Risk | Mitigation |
|---|---|
| `ImportError` shadows Python builtin | Base class named `ImportErrorBase` |
| SQLite + filesystem not atomic together | Staging + explicit finalization + recovery inspection; documented |
| Cancellation during COMMITTING | Documented policy: not honoured; job completes or fails |
| `DatasetVersion` has no "pending" state | Finalization = `set_current_version`; unfinalized versions are detectable for recovery |
| Task body re-raising `TaskCancelledError` | Job finalized as CANCELLED before re-raise so TaskManager also reports CANCELLED |

## 6. Layer Rules to Preserve

- Domain: no PyQt6, no SQLAlchemy, no infrastructure/application imports.
- Application: no GUI imports (infrastructure imports allowed, as in Phase 01).
- Infrastructure: no GUI imports.

## 7. Conclusion

All required infrastructure exists. M04 adds the import engine on top of M01–M03 without
duplicating any service. No M01–M03 contract changes are required.
