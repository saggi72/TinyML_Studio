# PHASE 02 PREFLIGHT — Data Management Readiness

**Date:** 2026-12-08
**Target:** Phase 02 — Data Management
**Mode:** Preflight verification only — no Phase 02 modules implemented

---

## 1. Reusable Infrastructure (verified by runtime probe)

| Component | Interface | Verified | Reuse in Phase 02 |
|---|---|---|---|
| Project Manager | `ProjectManager` (`application/project/`) | ✔ create/open/save/close/rename/validate | Dataset import targets the current project |
| Project Config | `ProjectConfigManager`, `ProjectConfig` (`infrastructure/config/`) | ✔ load/save/roundtrip | Dataset defaults (paths, formats) can live here |
| SQLite infrastructure | `Database` (`infrastructure/database/`) | ✔ init/transactions/metadata | Dataset metadata tables |
| Repository conventions | `ProjectRepository` ABC + `FileProjectRepository` | ✔ | Follow the same ABC + file-backed pattern for `DatasetRepository` |
| Logging | `get_logger`, `setup_logging`, `EventBusLogHandler` | ✔ | Dataset import logging + GUI log panel |
| Event Bus | `EventBus` + `EventType` | ✔ | Add `dataset.*` events |
| Task Manager | `TaskManager`, `TaskContext` | ✔ submit/progress/cancel | Long-running dataset import jobs |
| Domain exceptions | `TinyMLException` hierarchy | ✔ | Add `DatasetError(TinyMLException)` |
| Workflow foundation | `Workflow`, `WorkflowNode`, `PortDataType.DATASET` | ✔ | Dataset nodes in workflows |
| Application bootstrap | `bootstrap()` composition root | ✔ | Register `DatasetService` alongside existing services |
| DI conventions | `ServiceRegistry` (type-keyed) | ✔ | Register dataset services by type |

## 2. Interfaces to Reuse (do not duplicate)

| Need in Phase 02 | Reuse | Do not create |
|---|---|---|
| Project context | `ProjectManager.current_project` | A second project registry |
| Project-scoped settings | `ProjectConfigManager` | A dataset-specific config file |
| Persistence | `Database.session()` | A second SQLite connection |
| Background import | `TaskManager.submit()` | A new thread pool |
| Notifications | `EventBus.emit()` + `EventType` | Direct widget calls |
| File writes | `atomic_write_json` / `atomic_write_text` | Ad-hoc `open().write()` |
| Paths | `AppPaths` | Hardcoded directories |
| Errors | `TinyMLException` subclasses | Bare `Exception` |

## 3. Dataset Metadata — Independent Domain Concept

Per the remediation constraints, dataset metadata must **not** be merged into
`ProjectConfig`. Phase 02 should introduce:

- `domain/dataset/dataset_metadata.py` — its own schema and lifecycle.
- `domain/dataset/repository.py` — `DatasetRepository` ABC.
- `infrastructure/repositories/dataset_repository.py` — implementation.
- `application/data/dataset_service.py` — use cases.
- `adapters/datasets/` — CSV, Excel, NPY, Parquet, image dataset adapters.

`DatasetReference` (already present) remains the lightweight pointer; metadata is richer.

## 4. Preflight Probe Results

Runtime probe against the current build:

| # | Check | Result |
|---|---|---|
| 1 | ProjectManager reuse | PASS — project created |
| 2 | ProjectConfig reuse | PASS — notes roundtrip |
| 3 | Database reuse | PASS — schema_version=1 |
| 4 | EventBus reuse | PASS — history populated |
| 5 | TaskManager reuse | PASS — service resolved |
| 6 | DatasetReference exists | PASS |
| 7 | Project `datasets/` directory | PASS |

## 5. Gaps to Address During Phase 02 (non-blocking)

| Gap | Impact | Action |
|---|---|---|
| No database migration runner | Schema changes need manual handling | Add before first dataset table |
| No user-level config scope | Minor | Add if dataset defaults need user overrides |
| `DatasetReference` lacks serialization | Cannot persist references yet | Add `to_dict`/`from_dict` with dataset metadata |
| No `dataset.*` event types | GUI cannot react to dataset events | Extend `EventType` |
| No git baseline commit | No diffable baseline | Commit Phase 01 first (commands below) |

## 6. Git Baseline Commands (manual)

```powershell
git add .gitignore README.md REPOSITORY_AUDIT.md PHASE_01_COMPLETION_REPORT.md pyproject.toml
git add src tests profiles scripts docs
git add artifacts/.gitkeep logs/.gitkeep plugins/.gitkeep projects/.gitkeep
git commit -m "feat: phase 01 core application architecture"
```

`.idea/` is already unstaged and ignored by `.gitignore`.

## 7. Conclusion

# PHASE 02 – PREFLIGHT READY

All required infrastructure is present, verified at runtime, and reusable without
duplication. The gaps listed in §5 are additive and can be handled inside Phase 02.
