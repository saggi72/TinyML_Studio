# 04 — FUNCTIONAL TEST REPORT (Validation Stage 3)

**Date:** 2026-12-08
**Environment:** Windows, Python 3.12.3, `QT_QPA_PLATFORM=offscreen`

---

## 1. Test Suite Execution

### Command

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.venv\Scripts\python.exe -m pytest -v --tb=short
```

### Result

| Metric | Value |
|---|---|
| Total collected | **103** |
| Passed | **103** |
| Failed | **0** |
| Skipped | **0** |
| Errors | **0** |
| Duration | 4.79 s |
| Exit code | 0 |

### Breakdown by suite

| Suite | File | Tests | Result |
|---|---|---:|---|
| Unit — config | `tests/unit/test_config_manager.py` | 8 | PASS |
| Unit — database | `tests/unit/test_database.py` | 4 | PASS |
| Unit — deployment | `tests/unit/test_deployment.py` | 9 | PASS |
| Unit — event bus | `tests/unit/test_event_bus.py` | 7 | PASS |
| Unit — hardware | `tests/unit/test_hardware_profiles.py` | 8 | PASS |
| Unit — logging | `tests/unit/test_logging.py` | 5 | PASS |
| Unit — plugins | `tests/unit/test_plugins.py` | 9 | PASS |
| Unit — project manager | `tests/unit/test_project_manager.py` | 7 | PASS |
| Unit — project repository | `tests/unit/test_project_repository.py` | 8 | PASS |
| Unit — task manager | `tests/unit/test_task_manager.py` | 6 | PASS |
| Unit — workflow | `tests/unit/test_workflow.py` | 11 | PASS |
| Integration | `tests/integration/test_bootstrap_integration.py` | 11 | PASS |
| GUI | `tests/gui/test_main_window.py` | 6 | PASS |
| Architecture | `tests/architecture/test_layers.py` | 4 | PASS |
| **Total** | | **103** | **PASS** |

Evidence: `evidence/pytest_full_output.txt`, `evidence/pytest_coverage_output.txt`.

## 2. Independent Functional Verification

A separate black-box script (`scripts/validate_phase01.py`) was written for this
validation. It does not reuse the project test suite.

### Command

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.venv\Scripts\python.exe scripts\validate_phase01.py
```

### Result: 15 PASS / 0 FAIL

| ID | Check | Result | Detail |
|---|---|---|---|
| V03-01 | Bootstrap initializes services, emits `application.started` | PASS | services=14 |
| V03-02 | Project persists across **new service instances** (restart simulation) | PASS | reopened, schema=1 |
| V03-03 | Corrupted `project.json` rejected | PASS | `PROJECT_CORRUPTED` |
| V03-04 | Unsupported project schema rejected | PASS | `PROJECT_SCHEMA_UNSUPPORTED` |
| V03-05 | Invalid config parse does not overwrite file | PASS | original intact |
| V03-06 | Event bus isolates failing subscribers | PASS | healthy subscriber received |
| V03-07 | Task cancellation actually stops work | PASS | CANCELLED after 1/500 ticks |
| V03-08 | Task failure captured with error | PASS | error='intentional' |
| V03-09 | Workflow serialize/load fidelity | PASS | id, nodes, edges preserved |
| V03-10 | Cyclic workflow rejected at save | PASS | `CYCLE_DETECTED` |
| V03-11 | Hardware profiles load; unverified values null | PASS | 2 profiles, all NOT_VERIFIED |
| V03-12 | Duplicate hardware target rejected | PASS | `DUPLICATE_PROFILE` |
| V03-13 | Deployment reports NOT_IMPLEMENTED (both modes) | PASS | honest status |
| V03-14 | GUI launches, runs event loop, exits cleanly | PASS | exit code 0 |
| V03-15 | Log records forwarded to GUI event bus | PASS | `log.message` event |

Evidence: `evidence/independent_functional_verification.json`.

## 3. Targeted Gap Probes

Additional one-off probes for requirements not covered by the suite:

| ID | Probe | Finding | Verdict |
|---|---|---|---|
| V03-04 | Hardware profile JSON load | Works | PASS |
| V03-05 | Unknown fields in profile | Silently ignored | PARTIAL |
| V03-06 | Deployment language validation | Delegated to adapters (none) | PARTIAL |
| V03-07 | Log rotation | 3 files created (log, .1, .2) | PASS |
| V03-10 | Task QUEUED state | Observable | PASS |
| V03-18 | GUI task notification | Status bar shows "Task completed" | PASS |
| V03-20 | Invalid project path | `ProjectError` | PASS |
| V03-21 | All 8 deployment contracts | All present | PASS |
| V03-22 | Workflow schema 999 on load | **Accepted** (no validation) | **GAP** |
| V03-23 | Logging failure isolation | Isolated, no crash | PASS |
| V03-25 | Unknown capabilities | Accepted as-is | PASS |
| V03-26 | Concurrent event publish | 500/500 delivered | PASS |

## 4. Functional Area Results

| Area | Method | Result |
|---|---|---|
| Application Bootstrap | suite + probe | PASS |
| MainWindow & Navigation | GUI tests + probe | PASS |
| Project Manager | suite + restart probe | PASS |
| Configuration Manager | suite + gap probes | PARTIAL (config variants missing) |
| Logging System | suite + rotation probe | PASS |
| Event Bus | suite + concurrency probe | PASS |
| Task Manager | suite + cancellation probe | PASS |
| Domain Model | suite + serialization probe | PARTIAL (Dataset/Model refs) |
| Plugin Foundation | suite + capability probe | PARTIAL (no capability query) |
| Workflow Graph | suite + schema probe | PARTIAL (no remove, no version check) |
| Hardware Profiles | suite + JSON probe | PASS |
| Deployment Interface | suite + mode probe | PASS |

## 5. Limitations of This Testing

- No physical hardware → hardware deployment paths not exercised (correctly `NOT_IMPLEMENTED`).
- GUI tested offscreen only; no visual/interaction testing on a real display.
- No MyPy type checking (not installed).
- Restart simulation uses new service instances, not an actual process restart.
