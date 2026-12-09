# PHASE 02 — M01–M03 REPOSITORY AUDIT

**Date:** 2026-12-08
**Scope:** Dataset Domain Model (M01), Dataset Repository (M02), Dataset Storage Manager (M03)
**Status:** Audit complete — implementation may proceed

---

## 1. Current Source Tree (relevant parts)

```
src/tinyml/
├── core/
│   ├── exceptions.py          # TinyMLException hierarchy
│   ├── bootstrap.py           # composition root (only core module importing infra/app/adapters)
│   └── service_registry.py    # type-keyed DI
├── domain/
│   ├── dataset/dataset_reference.py   # lightweight pointer (no serialization)
│   ├── project/{project,repository}.py
│   ├── workflow/, hardware/, deployment/, model/
├── infrastructure/
│   ├── database/{database,models}.py  # SQLite + SQLAlchemy 2.x
│   ├── repositories/project_repository.py
│   ├── storage/{atomic_file,paths}.py
│   └── config/{config_manager,project_config_manager,schema}.py
├── application/{project,workflow,hardware,deployment}/
└── gui/
```

## 2. Interfaces to Reuse (verified by reading source)

| Interface | Location | Reuse decision |
|---|---|---|
| `Database.session()` | `infrastructure/database/database.py` | **Reuse** — context manager with commit/rollback; supports the transaction model needed by M02 |
| `Database.engine` | same | **Reuse** — migration runner needs raw engine |
| `AppMetadataRecord` | `infrastructure/database/models.py` | **Reuse** — stores `schema_version` key |
| `Base` (DeclarativeBase) | same | **Reuse** — new dataset ORM models join the same metadata |
| `atomic_write_json` / `atomic_write_text` | `infrastructure/storage/atomic_file.py` | **Reuse** — M03 metadata writes |
| `AppPaths` | `infrastructure/storage/paths.py` | **Reuse** — no new path roots |
| `Project.project_path` / `subdirectory()` | `domain/project/project.py` | **Reuse** — dataset storage root = `<project>/datasets/` |
| `TinyMLException` | `core/exceptions.py` | **Extend** — add `DatasetError` |
| `ServiceRegistry` | `core/service_registry.py` | **Reuse** — register dataset repository in bootstrap |
| `ProjectRepository` ABC pattern | `domain/project/repository.py` | **Follow** — same ABC-in-domain, impl-in-infrastructure convention |
| Architecture tests | `tests/architecture/test_layers.py` | **Must keep passing** — domain must not import infrastructure/application/adapters/GUI |

## 3. Constraints Discovered

1. **Domain uses dataclasses, not Pydantic.** `Project`, `Workflow`, `HardwareProfile` are all
   dataclasses. M01 will use dataclasses for consistency (prompt allows Pydantic only if
   consistent with existing conventions — it is not).
2. **IDs are `uuid.uuid4().hex` strings**, not `uuid.UUID` objects. M01 keeps this convention.
3. **Timestamps are `datetime.now(UTC)`** (timezone-aware). M01 keeps this.
4. **`Database.initialize()` currently calls `Base.metadata.create_all`.** Adding dataset tables
   to `Base.metadata` would create them without migration tracking. **`initialize()` must be
   changed to run the migration runner instead.** This is a controlled change to Phase 01
   behavior; existing tests assert against `DATABASE_SCHEMA_VERSION` symbolically, so bumping
   the constant is safe.
5. **SQLite DDL auto-commit quirk:** pysqlite may implicitly commit before DDL. Migrations must
   therefore be **idempotent** (`checkfirst=True`) so a partial failure can be safely re-run.
   This limitation will be documented, not hidden.
6. **`DatasetReference` is frozen and has no serialization.** M01 adds `to_dict`/`from_dict`
   without turning it into a Dataset entity.

## 4. Files That Must Change

| File | Change |
|---|---|
| `core/exceptions.py` | Add `DatasetError` |
| `domain/dataset/dataset_reference.py` | Add `to_dict` / `from_dict` |
| `domain/dataset/__init__.py` | Export new entities |
| `infrastructure/database/models.py` | Add `DatasetRecord`, `DatasetVersionRecord` |
| `infrastructure/database/database.py` | Replace `create_all` with migration runner |
| `infrastructure/database/__init__.py` | Export migration API |
| `infrastructure/repositories/__init__.py` | Export `SqliteDatasetRepository` |
| `infrastructure/storage/__init__.py` | Export `DatasetStorage` |
| `core/bootstrap.py` | Register `SqliteDatasetRepository` |

## 5. Files to Create

| File | Milestone |
|---|---|
| `domain/dataset/dataset.py` | M01 |
| `domain/dataset/version.py` | M01 |
| `domain/dataset/schema.py` | M01 |
| `domain/dataset/file_reference.py` | M01 |
| `domain/dataset/statistics.py` | M01 |
| `domain/dataset/repository.py` | M02 |
| `infrastructure/database/migrations.py` | M02 |
| `infrastructure/repositories/dataset_repository.py` | M02 |
| `infrastructure/storage/dataset_storage.py` | M03 |
| `tests/unit/test_dataset_domain.py` | M01 |
| `tests/unit/test_dataset_reference.py` | M01 |
| `tests/unit/test_migrations.py` | M02 |
| `tests/integration/test_dataset_repository.py` | M02 |
| `tests/integration/test_dataset_storage.py` | M03 |

## 6. Database State Analysis

| State | Current content | Migration path |
|---|---|---|
| Fresh database | No tables | Runner creates `app_metadata`, applies migration 1 (Phase 01 tables), migration 2 (dataset tables) |
| Phase 01 database | `app_metadata` (schema_version=1), `tasks` | Runner reads version 1, applies migration 2 only |
| Already migrated | schema_version=2 | Runner is a no-op (idempotent) |

`DATABASE_SCHEMA_VERSION` will become `"2"` (latest migration). The Phase 01 tables are
**not modified** — migration 1 uses `checkfirst=True` so existing tables are untouched.

## 7. Storage Layout Decision

The prompt proposes `projects/project_id/datasets/...`. The repository's actual convention is
that a project lives at a **user-chosen path** (`Project.project_path`), with a `datasets/`
subdirectory already created by `FileProjectRepository`. M03 therefore uses:

```
<project.project_path>/datasets/<dataset_id>/
    dataset.json
    versions/v0001/{metadata.json, schema.json, source/, data/}
    previews/
    cache/
```

This respects existing conventions and avoids hardcoding the application working directory.

## 8. Conclusion

All required infrastructure exists and is reusable. The only controlled change to Phase 01
behavior is `Database.initialize()` switching from `create_all` to the migration runner.
No duplicate services will be created.
