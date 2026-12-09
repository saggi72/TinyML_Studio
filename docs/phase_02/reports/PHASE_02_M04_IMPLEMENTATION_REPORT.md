# PHASE 02 — M04 IMPLEMENTATION REPORT

**Date:** 2026-12-09
**Scope:** M04 Import Engine Foundation
**Status:** M04 COMPLETE

---

## 1. Executive Summary

The import engine foundation is implemented, integrated and tested. It provides a
format-independent `DataReader` port, a format detector with evidence, a dependency-injected
adapter registry, a ten-stage pipeline with staging and recovery, an `ImportService` public
API, Task Manager execution, Event Bus lifecycle events, cooperative cancellation and
failure-injection coverage.

**Test results: 298 passed, 1 skipped (POSIX-only), 0 failed. Coverage: 85%. Ruff: clean.
Architecture tests: 4/4. Phase 01 independent verification: 15/15 PASS.**

No production format readers are registered — CSV/Excel/JSON/Parquet/image import is
**not** claimed and remains M05 work.

## 2. Repository Audit

See `docs/phase_02/architecture/PHASE_02_M04_AUDIT.md`. All M01–M03 components verified and reused;
no duplicate infrastructure created.

## 3. Existing Components Reused

`TaskManager`/`TaskContext`, `EventBus`/`EventType`, `DatasetRepository`,
`DatasetStorage`, `ProjectManager`, `TinyMLException`, `ServiceRegistry`, `bootstrap()`,
`atomic_write_json`.

## 4. New Components

| Layer | File |
|---|---|
| Domain | `domain/importing/status.py`, `request.py`, `result.py`, `job.py`, `reader.py`, `detection.py`, `registry.py`, `__init__.py` |
| Application | `application/importing/pipeline.py`, `import_service.py`, `__init__.py` |
| Infrastructure | `infrastructure/importing/format_detector.py`, `staging.py`, `test_reader.py`, `__init__.py` |

## 5. Modified Components

| File | Change |
|---|---|
| `core/exceptions.py` | Added `ImportErrorBase` + 11 import exceptions |
| `core/events/event_types.py` | Added 9 `dataset.import.*` events |
| `core/bootstrap.py` | Registers `ReaderAdapterRegistry`, `FileFormatDetector`, `ImportService` |

## 6. Architecture

Domain → Application → Infrastructure with the existing layer rules. Domain has no PyQt6,
SQLAlchemy or Pandas dependency (enforced by architecture tests).

## 7. Import State Machine

`PENDING → INSPECTING → READY → IMPORTING → COMMITTING → COMPLETED`, with `FAILED`,
`CANCELLING`, `CANCELLED` branches. Terminal states cannot transition. See
`PHASE_02_M04_IMPORT_STATE_MACHINE.md`.

## 8. Adapter Contract

`DataReader` with `inspect()`, `preview()`, `read()`, `get_schema()`; normalized
`ReadBatch`; adapter metadata with status and capabilities. See
`PHASE_02_M04_ADAPTER_CONTRACT.md`.

## 9. Task Manager Integration

`submit_import` uses `TaskManager.submit("dataset_import", ...)`; cancellation flows through
`TaskContext.check_cancelled`. No new thread pool.

## 10. Event Bus Integration

Nine lifecycle events; terminal events are emitted once, after persistence and cleanup.
No source content is emitted.

## 11. Storage and Recovery

Staging under `<project>/datasets/.staging/<import_id>/`; final artifacts under
`<project>/datasets/<dataset_id>/versions/vNNNN/source/`; recovery records under
`<project>/datasets/.recovery/`. See `PHASE_02_M04_RECOVERY_DESIGN.md`.

## 12. Tests Executed

| Suite | File | Count | Result |
|---|---|---|---|
| Import domain | `tests/unit/test_import_domain.py` | 26 | PASS |
| Format detector | `tests/unit/test_format_detector.py` | 10 | PASS |
| Adapter registry | `tests/unit/test_adapter_registry.py` | 14 | PASS |
| Import engine | `tests/integration/test_import_engine.py` | 22 | PASS |
| Failure injection | `tests/integration/test_import_failure_injection.py` | 6 | PASS |
| **M04 total** | | **78** | **PASS** |

## 13. Actual Test Results

```
pytest -q                      -> 298 passed, 1 skipped in 13.96s
pytest --cov=tinyml            -> 85% (3652 statements)
ruff check src tests           -> All checks passed
pytest tests/architecture -q   -> 4 passed
scripts/validate_phase01.py    -> 15/15 PASS, exit 0
```

The single skip is a POSIX-only permission test (`NOT_APPLICABLE` on Windows).

## 14. Regression Results

Phase 01 (128 tests) and M01–M03 (92 tests) all still pass. Test count: 220 → 298 (+78).

## 15. Known Limitations

- No production readers (M05).
- SQLite and filesystem are not one atomic transaction; recovery is explicit.
- Cancellation during COMMITTING is not honoured (documented).
- Job/result state is in memory; only dataset/version metadata survives restart.
- No automatic recovery action (inspect/discard only).

## 16. Defect Register

| ID | Severity | Description | Status |
|---|---|---|---|
| M04-D01 | HIGH | Job was marked terminal before staging cleanup finished, so observers could see FAILED while staging still existed | **FIXED** — cleanup now runs before terminal transition; covered by `test_failure_during_staging` |
| M04-D02 | MEDIUM | `TaskCancelledError` from a checkpoint was wrapped as `ImportExecutionError` instead of `ImportCancelledError` | **FIXED** — stage boundary re-raises it; covered by `test_cancellation_produces_cancelled` |
| M04-D03 | MEDIUM | Detector could not recognize adapter-specific extensions | **FIXED** — `extra_candidates` parameter; covered by import engine tests |
| M04-D04 | LOW | Pipeline did not advance job status through the state machine | **FIXED** — `STAGE_STATUS` mapping; covered by all pipeline tests |
| M04-D05 | LOW | `TestOnlyReader` was collected by pytest | **FIXED** — `__test__ = False` |

## 17. M05 Readiness

M05 can add production readers by implementing `DataReader` and registering an
`AdapterInfo`. No core changes required. The detector accepts `extra_candidates` for new
extensions. See `docs/phase_02/development/IMPORT_ENGINE_DEVELOPER_GUIDE.md`.

---

# M04 COMPLETE
