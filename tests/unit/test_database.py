"""Unit tests for the database foundation."""

from __future__ import annotations

from pathlib import Path

from tinyml.infrastructure.database.database import DATABASE_SCHEMA_VERSION, Database
from tinyml.infrastructure.database.models import TaskRecord


def test_initialize_creates_schema(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")

    database.initialize()

    assert database.get_metadata("schema_version") == DATABASE_SCHEMA_VERSION
    database.dispose()


def test_metadata_roundtrip(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    database.initialize()

    database.set_metadata("install_id", "abc123")

    assert database.get_metadata("install_id") == "abc123"
    assert database.all_metadata()["install_id"] == "abc123"
    database.dispose()


def test_session_rollback_on_error(tmp_path: Path) -> None:
    database = Database(tmp_path / "test.db")
    database.initialize()

    try:
        with database.session() as session:
            session.add(TaskRecord(task_id="t1", task_type="demo", task_name="x", status="RUNNING"))
            raise RuntimeError("rollback")
    except RuntimeError:
        pass

    with database.session() as session:
        assert session.get(TaskRecord, "t1") is None
    database.dispose()


def test_persistence_across_instances(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    first = Database(path)
    first.initialize()
    first.set_metadata("key", "value")
    first.dispose()

    second = Database(path)
    second.initialize()
    assert second.get_metadata("key") == "value"
    second.dispose()
