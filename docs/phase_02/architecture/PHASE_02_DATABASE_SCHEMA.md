# PHASE 02 — DATABASE SCHEMA & MIGRATIONS (M02)

**Date:** 2026-12-08
**Scope:** Dataset repository, migration runner
**Engine:** SQLite via SQLAlchemy 2.x, foreign keys enforced per connection (`PRAGMA foreign_keys=ON`).

---

## 1. Schema Versions

| Version | Migration | Tables |
|---|---|---|
| 1 | `phase01_core_tables` | `app_metadata`, `tasks` |
| 2 | `dataset_tables` | `datasets`, `dataset_versions` |

`LATEST_SCHEMA_VERSION = 2`. The applied version is stored in
`app_metadata.schema_version`.

## 2. Tables

### datasets

| Column | Type | Constraints |
|---|---|---|
| `dataset_id` | VARCHAR(64) | PRIMARY KEY |
| `project_id` | VARCHAR(64) | indexed |
| `name` | VARCHAR(256) | |
| `dataset_type` | VARCHAR(32) | |
| `lifecycle` | VARCHAR(32) | default `active` |
| `description` | TEXT | |
| `metadata_json` | TEXT | JSON snapshot |
| `current_version` | INTEGER | nullable |
| `created_at` / `updated_at` | DATETIME | UTC |

### dataset_versions

| Column | Type | Constraints |
|---|---|---|
| `version_id` | VARCHAR(64) | PRIMARY KEY |
| `dataset_id` | VARCHAR(64) | FK → `datasets.dataset_id` ON DELETE CASCADE, indexed |
| `version_number` | INTEGER | UNIQUE(`dataset_id`, `version_number`) |
| `content_checksum` | VARCHAR(128) | |
| `payload_json` | TEXT | full version snapshot |
| `created_at` | DATETIME | UTC |

Large files are **never** stored as BLOBs; only metadata and JSON snapshots live in SQLite.

## 3. Migration Runner

`infrastructure/database/migrations.py`:

- `Migration(version, name, apply)` — ordered steps.
- `get_current_version(engine)` — reads `app_metadata.schema_version`; returns 0 for a
  fresh database; raises `DATABASE_SCHEMA_INVALID` for a non-numeric value.
- `run_migrations(engine)` — applies pending migrations in order, records each version,
  returns the final version.
- `LATEST_SCHEMA_VERSION` — highest supported version.

### Behavior matrix

| Database state | Action |
|---|---|
| Fresh (no tables) | Runs migration 1 then 2 |
| Phase 01 (version 1) | Backs up the file, runs migration 2 only |
| Up to date (version 2) | No-op |
| Newer than build (e.g. 999) | `DATABASE_SCHEMA_TOO_NEW` |
| Invalid recorded version | `DATABASE_SCHEMA_INVALID` |

### Idempotency and SQLite DDL

Every migration uses `checkfirst=True`. SQLite may auto-commit before DDL, so a migration
that fails midway can be safely re-run. This limitation is documented rather than hidden.

### Backup strategy

Before upgrading an existing database file, a timestamped copy is written next to it
(`<name>.backup-YYYYMMDDTHHMMSSZ`). In-memory databases are skipped. Backup failure aborts
the migration with `DATABASE_BACKUP_ERROR`.

## 4. Repository Contract

`domain/dataset/repository.py` — `DatasetRepository` ABC:

`create_dataset`, `get_dataset`, `list_datasets(project_id, lifecycle=None)`,
`update_dataset`, `archive_dataset`, `delete_dataset`, `create_version`, `get_version`,
`list_versions`, `set_current_version`.

Implementation: `infrastructure/repositories/dataset_repository.py` —
`SqliteDatasetRepository(Database)`.

### Guarantees

| Requirement | Mechanism |
|---|---|
| Unique dataset IDs | PRIMARY KEY + `DATASET_DUPLICATE` |
| Unique version numbers per dataset | UNIQUE constraint + `DATASET_VERSION_DUPLICATE` |
| Foreign-key integrity | FK + explicit dataset existence check before version insert |
| Transaction-safe writes | `Database.session()` commit/rollback |
| Deterministic ordering | `ORDER BY created_at, dataset_id` / `ORDER BY version_number` |
| Project-scoped ownership | `list_datasets` filters by `project_id` |
| Missing records | `DATASET_NOT_FOUND` / `DATASET_VERSION_NOT_FOUND` |
| No duplicate connections | Single shared `Database` instance |
| No GUI dependency | Infrastructure layer only |

### SQLite timezone note

SQLite drops timezone info on read; the repository restores UTC awareness
(`_as_utc`) so domain objects always carry timezone-aware timestamps.

## 5. Test Coverage (M02)

- `tests/unit/test_migrations.py` — fresh database, idempotency, Phase 01 upgrade in
  place, backup creation, newer-version rejection, invalid version rejection, in-memory.
- `tests/integration/test_dataset_repository.py` — create/get, duplicate rejection,
  update, deterministic listing, project isolation, lifecycle filter, archive, delete
  with version cleanup, multiple versions, duplicate version rejection, missing records,
  set current version, payload round-trip, transaction rollback.
