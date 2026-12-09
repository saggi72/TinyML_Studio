"""Unit tests for the database migration runner (M02)."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect

from tinyml.core.exceptions import DatabaseError
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.migrations import (
    LATEST_SCHEMA_VERSION,
    SCHEMA_VERSION_KEY,
    get_current_version,
    run_migrations,
)


def test_fresh_database_migrates_to_latest(tmp_path: Path) -> None:
    database = Database(tmp_path / "fresh.db")

    database.initialize()

    assert database.get_metadata(SCHEMA_VERSION_KEY) == str(LATEST_SCHEMA_VERSION)
    tables = set(inspect(database.engine).get_table_names())
    assert {"app_metadata", "tasks", "datasets", "dataset_versions"} <= tables
    database.dispose()


def test_migration_is_idempotent(tmp_path: Path) -> None:
    database = Database(tmp_path / "idempotent.db")
    database.initialize()

    version = run_migrations(database.engine)
    version_again = run_migrations(database.engine)

    assert version == version_again == LATEST_SCHEMA_VERSION
    database.dispose()


def test_phase01_database_upgrades_in_place(tmp_path: Path) -> None:
    """Simulate a Phase 01 database: only app_metadata + tasks, version 1."""
    from sqlalchemy.orm import Session

    from tinyml.infrastructure.database.models import AppMetadataRecord, TaskRecord

    path = tmp_path / "phase01.db"
    database = Database(path)
    # Build the Phase 01 state manually (no dataset tables).
    AppMetadataRecord.__table__.create(database.engine, checkfirst=True)
    TaskRecord.__table__.create(database.engine, checkfirst=True)
    with Session(database.engine) as session:
        session.add(AppMetadataRecord(key=SCHEMA_VERSION_KEY, value="1"))
        session.add(
            TaskRecord(task_id="t1", task_type="demo", task_name="existing", status="COMPLETED")
        )
        session.commit()

    assert get_current_version(database.engine) == 1

    database.initialize()

    assert database.get_metadata(SCHEMA_VERSION_KEY) == str(LATEST_SCHEMA_VERSION)
    tables = set(inspect(database.engine).get_table_names())
    assert "datasets" in tables
    # Phase 01 data preserved.
    with Session(database.engine) as session:
        assert session.get(TaskRecord, "t1").task_name == "existing"
    database.dispose()


def test_upgrade_creates_backup_file(tmp_path: Path) -> None:
    from sqlalchemy.orm import Session

    from tinyml.infrastructure.database.models import AppMetadataRecord, TaskRecord

    path = tmp_path / "backup.db"
    database = Database(path)
    AppMetadataRecord.__table__.create(database.engine, checkfirst=True)
    TaskRecord.__table__.create(database.engine, checkfirst=True)
    with Session(database.engine) as session:
        session.add(AppMetadataRecord(key=SCHEMA_VERSION_KEY, value="1"))
        session.commit()

    database.initialize()

    backups = list(tmp_path.glob("backup.db.backup-*"))
    assert backups, "expected a backup file before upgrading"
    database.dispose()


def test_newer_schema_version_rejected(tmp_path: Path) -> None:
    from sqlalchemy.orm import Session

    from tinyml.infrastructure.database.models import AppMetadataRecord

    database = Database(tmp_path / "future.db")
    AppMetadataRecord.__table__.create(database.engine, checkfirst=True)
    with Session(database.engine) as session:
        session.add(AppMetadataRecord(key=SCHEMA_VERSION_KEY, value="999"))
        session.commit()

    with pytest.raises(DatabaseError, match="newer than this build"):
        database.initialize()
    database.dispose()


def test_invalid_recorded_version_rejected(tmp_path: Path) -> None:
    from sqlalchemy.orm import Session

    from tinyml.infrastructure.database.models import AppMetadataRecord

    database = Database(tmp_path / "invalid.db")
    AppMetadataRecord.__table__.create(database.engine, checkfirst=True)
    with Session(database.engine) as session:
        session.add(AppMetadataRecord(key=SCHEMA_VERSION_KEY, value="not-a-number"))
        session.commit()

    with pytest.raises(DatabaseError, match="Invalid recorded schema version"):
        get_current_version(database.engine)
    database.dispose()


def test_in_memory_database_migrates() -> None:
    database = Database(":memory:")

    database.initialize()

    assert database.get_metadata(SCHEMA_VERSION_KEY) == str(LATEST_SCHEMA_VERSION)
    database.dispose()
