"""Failure injection tests for the import pipeline (M04).

Each test injects a failure at a critical boundary and verifies that no false COMPLETED
status is produced and that recovery information is preserved when metadata was committed.
Each test uses its own project directory and database so tests never share state.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from tinyml.application.importing.import_service import ImportService
from tinyml.core.events.event_bus import EventBus
from tinyml.core.tasks.task_manager import TaskManager
from tinyml.domain.importing import AdapterInfo, ImportRequest, ImportStatus, ReaderAdapterRegistry
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.importing.format_detector import FileFormatDetector
from tinyml.infrastructure.importing.test_reader import TEST_FORMAT_ID, TestOnlyReader
from tinyml.infrastructure.repositories.dataset_repository import SqliteDatasetRepository


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def env(tmp_path: Path, qapp: QApplication):
    """Isolated project + database + service for one test."""
    project = tmp_path / "project"
    project.mkdir()
    database = Database(tmp_path / "inject.db")
    database.initialize()
    repository = SqliteDatasetRepository(database)
    registry = ReaderAdapterRegistry()
    registry.register(
        AdapterInfo(
            format_id=TEST_FORMAT_ID,
            supported_extensions=(".testdata",),
            reader_version="0.0.1-test",
            test_only=True,
        ),
        factory=TestOnlyReader,
    )
    bus = EventBus()
    task_manager = TaskManager(bus, max_threads=2)
    detector = FileFormatDetector(extra_candidates={".testdata": TEST_FORMAT_ID})
    service = ImportService(repository, detector, registry, task_manager, bus)
    yield {
        "project": project,
        "repository": repository,
        "registry": registry,
        "service": service,
        "task_manager": task_manager,
    }
    task_manager.wait_for_done(5000)
    database.dispose()


def _request(project: Path, name: str = "Injected") -> ImportRequest:
    source = project / f"data_{name}.testdata"
    source.write_text("a\nb\nc\n", encoding="utf-8")
    return ImportRequest(project_id="p1", source_files=(source,), dataset_name=name)


def _wait(service: ImportService, import_id: str, timeout: float = 10.0) -> ImportStatus:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QApplication.processEvents()
        job = service.get_import_status(import_id)
        if job.is_terminal:
            return job.state
        time.sleep(0.01)
    raise AssertionError("import did not finish")


def test_failure_before_staging(env) -> None:
    """Missing source fails at REQUEST_VALIDATION."""
    project = env["project"]
    request = ImportRequest(
        project_id="p1",
        source_files=(project / "missing.testdata",),
        dataset_name="X",
    )

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED
    assert env["service"].get_import_result(request.import_id).status == ImportStatus.FAILED


def test_failure_during_staging(env) -> None:
    """Reader failure during IMPORT_EXECUTION fails the import and cleans staging."""
    project = env["project"]
    env["registry"].unregister(TEST_FORMAT_ID)
    env["registry"].register(
        AdapterInfo(
            format_id=TEST_FORMAT_ID,
            supported_extensions=(".testdata",),
            reader_version="0.0.1-test",
            test_only=True,
        ),
        factory=lambda: TestOnlyReader(fail_on_read=True),
    )
    request = _request(project, name="StagingFailure")

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED
    assert not (project / "datasets" / ".staging" / request.import_id).exists()


def test_failure_during_metadata_commit(env, monkeypatch) -> None:
    """A repository failure at METADATA_COMMIT must not report COMPLETED."""
    project = env["project"]
    request = _request(project, name="CommitFailure")

    def boom(*args, **kwargs):  # noqa: ANN002, ANN003
        raise RuntimeError("injected repository failure")

    monkeypatch.setattr(env["repository"], "create_version", boom)

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED
    assert env["service"].get_import_result(request.import_id).status == ImportStatus.FAILED


def test_failure_during_finalization_preserves_recovery(env, monkeypatch) -> None:
    """A failure at STORAGE_FINALIZATION leaves a recovery record."""
    project = env["project"]
    request = _request(project, name="FinalizationFailure")

    def boom(*args, **kwargs):  # noqa: ANN002, ANN003
        raise RuntimeError("injected finalization failure")

    monkeypatch.setattr(env["repository"], "set_current_version", boom)

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED
    records = env["service"].inspect_recovery(project)
    assert any(r.import_id == request.import_id and r.recoverable for r in records)


def test_failure_never_reports_completed(env, monkeypatch) -> None:
    """Across an injected failure the COMPLETED event must never be emitted."""
    project = env["project"]
    request = _request(project, name="NoFalseCompleted")
    completed_events: list[str] = []
    env["service"]._event_bus.subscribe(
        "dataset.import.completed", lambda e: completed_events.append(e.event_type)
    )

    def boom(*args, **kwargs):  # noqa: ANN002, ANN003
        raise RuntimeError("injected")

    monkeypatch.setattr(env["repository"], "create_version", boom)

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    assert completed_events == []


def test_cleanup_failure_does_not_mask_original_error(env, monkeypatch) -> None:
    """A staging cleanup failure must not turn a FAILED import into COMPLETED."""
    project = env["project"]
    request = ImportRequest(
        project_id="p1",
        source_files=(project / "missing.testdata",),
        dataset_name="X",
    )

    from tinyml.infrastructure.importing import staging

    def boom(self, import_id):  # noqa: ANN001
        raise staging.ImportStorageError("injected cleanup failure", code="X")

    monkeypatch.setattr(staging.StagingManager, "cleanup", boom)

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED
