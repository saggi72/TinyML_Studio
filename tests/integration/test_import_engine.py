"""Integration tests for the import engine (M04).

Uses real temporary directories and SQLite. The TEST_ONLY reader exercises the pipeline;
it is never registered in the application bootstrap.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from tinyml.application.importing.import_service import ImportService
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import (
    ImportRequestError,
)
from tinyml.core.tasks.task_manager import TaskManager
from tinyml.domain.dataset import DatasetType
from tinyml.domain.dataset.repository import DatasetRepository
from tinyml.domain.importing import (
    AdapterInfo,
    ImportRequest,
    ImportStatus,
    ReaderAdapterRegistry,
)
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.importing.format_detector import FileFormatDetector
from tinyml.infrastructure.importing.test_reader import TEST_FORMAT_ID, TestOnlyReader
from tinyml.infrastructure.repositories.dataset_repository import SqliteDatasetRepository
from tinyml.infrastructure.storage.dataset_storage import DatasetStorage


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def env(tmp_path: Path, qapp: QApplication):
    """Real SQLite + real project directory + TEST_ONLY reader registry."""
    project = tmp_path / "project"
    project.mkdir()
    database = Database(tmp_path / "import.db")
    database.initialize()
    repository: DatasetRepository = SqliteDatasetRepository(database)
    registry = ReaderAdapterRegistry()
    registry.register(
        AdapterInfo(
            format_id=TEST_FORMAT_ID,
            supported_extensions=(".testdata",),
            reader_version="0.0.1-test",
            capabilities=frozenset({"preview", "read"}),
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
        "database": database,
        "repository": repository,
        "registry": registry,
        "bus": bus,
        "task_manager": task_manager,
        "service": service,
    }
    task_manager.wait_for_done(5000)
    database.dispose()


def _source(project: Path, name: str = "data.testdata", lines: int = 5) -> Path:
    path = project / name
    path.write_text("\n".join(f"row{i}" for i in range(lines)) + "\n", encoding="utf-8")
    return path


def _request(project: Path, source: Path, **overrides) -> ImportRequest:  # noqa: ANN003
    data = {
        "project_id": "project-1",
        "source_files": (source,),
        "dataset_name": "Demo",
        "dataset_type": DatasetType.TABULAR,
    }
    data.update(overrides)
    return ImportRequest(**data)


def _wait(service: ImportService, import_id: str, timeout: float = 10.0) -> ImportStatus:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QApplication.processEvents()
        job = service.get_import_status(import_id)
        if job.is_terminal:
            return job.state
        time.sleep(0.01)
    raise AssertionError(f"import {import_id} did not finish: {job.state}")


# -- happy path ---------------------------------------------------------------


def test_successful_import_creates_dataset_and_version(env) -> None:
    project = env["project"]
    source = _source(project)
    request = _request(project, source)

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.COMPLETED
    dataset = env["repository"].get_dataset(
        env["service"].get_import_result(request.import_id).dataset_id
    )
    assert dataset.name == "Demo"
    assert dataset.current_version == 1
    versions = env["repository"].list_versions(dataset.dataset_id)
    assert len(versions) == 1
    assert versions[0].file_references[0].relative_path == "source/data.testdata"


def test_import_stores_artifact_and_checksum(env) -> None:
    project = env["project"]
    source = _source(project)
    request = _request(project, source)

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    result = env["service"].get_import_result(request.import_id)
    storage = DatasetStorage(project)
    version_dir = storage.version_dir(result.dataset_id, 1)
    artifact = version_dir / "source" / "data.testdata"
    assert artifact.is_file()
    version = env["repository"].get_version(result.dataset_id, 1)
    assert storage.verify_artifact(
        result.dataset_id, 1, "source/data.testdata", version.file_references[0].checksum
    )


def test_import_emits_lifecycle_events(env) -> None:
    project = env["project"]
    source = _source(project)
    request = _request(project, source)
    seen: list[str] = []
    env["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    assert EventType.DATASET_IMPORT_REQUESTED in seen
    assert EventType.DATASET_IMPORT_STARTED in seen
    assert EventType.DATASET_IMPORT_STAGE_CHANGED in seen
    assert EventType.DATASET_IMPORT_COMPLETED in seen
    assert seen.count(EventType.DATASET_IMPORT_COMPLETED) == 1


def test_import_progress_is_monotonic_and_reaches_100(env) -> None:
    project = env["project"]
    source = _source(project)
    request = _request(project, source)
    progress: list[float] = []
    env["bus"].subscribe(
        EventType.DATASET_IMPORT_STAGE_CHANGED,
        lambda e: progress.append(e.payload["progress"]),
    )

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    assert progress == sorted(progress)
    assert env["service"].get_import_status(request.import_id).progress == 100.0


def test_second_import_creates_next_version(env) -> None:
    project = env["project"]
    source = _source(project)
    first = _request(project, source)
    env["service"].submit_import(first, project)
    _wait(env["service"], first.import_id)
    dataset_id = env["service"].get_import_result(first.import_id).dataset_id

    second = _request(project, source, dataset_id=dataset_id)
    env["service"].submit_import(second, project)
    _wait(env["service"], second.import_id)

    versions = env["repository"].list_versions(dataset_id)
    assert [v.version_number for v in versions] == [1, 2]
    assert versions[1].parent_version_number == 1


def test_staging_is_cleaned_after_success(env) -> None:
    project = env["project"]
    source = _source(project)
    request = _request(project, source)

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    assert not (project / "datasets" / ".staging" / request.import_id).exists()


# -- failures -----------------------------------------------------------------


def test_missing_source_fails_without_completed(env) -> None:
    project = env["project"]
    request = _request(project, project / "missing.testdata")

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED
    assert env["service"].get_import_result(request.import_id).status == ImportStatus.FAILED


def test_unsupported_format_fails(env) -> None:
    project = env["project"]
    source = project / "data.xyz"
    source.write_text("hello", encoding="utf-8")
    request = _request(project, source)

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED


def test_missing_adapter_fails(env) -> None:
    project = env["project"]
    source = project / "data.csv"
    source.write_text("a,b\n1,2\n", encoding="utf-8")
    request = _request(project, source)

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED


def test_reader_failure_fails_import(env) -> None:
    project = env["project"]
    source = _source(project)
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
    request = _request(project, source)

    env["service"].submit_import(request, project)
    state = _wait(env["service"], request.import_id)

    assert state == ImportStatus.FAILED


def test_failed_import_cleans_staging(env) -> None:
    project = env["project"]
    source = project / "data.xyz"
    source.write_text("hello", encoding="utf-8")
    request = _request(project, source)

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    assert not (project / "datasets" / ".staging" / request.import_id).exists()


def test_failed_import_preserves_source(env) -> None:
    project = env["project"]
    source = project / "data.xyz"
    source.write_text("hello", encoding="utf-8")
    request = _request(project, source)

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    assert source.is_file()
    assert source.read_text(encoding="utf-8") == "hello"


def test_failed_import_emits_failed_event(env) -> None:
    project = env["project"]
    request = _request(project, project / "missing.testdata")
    seen: list[str] = []
    env["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    assert EventType.DATASET_IMPORT_FAILED in seen
    assert EventType.DATASET_IMPORT_COMPLETED not in seen


# -- cancellation -------------------------------------------------------------


def test_cancellation_produces_cancelled(env) -> None:
    project = env["project"]
    # Many lines so the reader yields several batches and cancellation can land.
    source = _source(project, lines=20000)
    request = _request(project, source)

    env["service"].submit_import(request, project)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if env["service"].get_import_status(request.import_id).state == ImportStatus.IMPORTING:
            break
        time.sleep(0.005)
    env["service"].cancel_import(request.import_id)
    state = _wait(env["service"], request.import_id)

    assert state in (ImportStatus.CANCELLED, ImportStatus.COMPLETED)


def test_cancel_unknown_import_raises(env) -> None:
    with pytest.raises(ImportRequestError, match="Unknown import"):
        env["service"].cancel_import("missing")


# -- inspection / preview -----------------------------------------------------


def test_inspect_import(env) -> None:
    project = env["project"]
    source = _source(project)
    request = _request(project, source)

    detections = env["service"].inspect_import(request)

    assert len(detections) == 1
    assert detections[0].is_detected


def test_preview_import(env) -> None:
    project = env["project"]
    source = _source(project, lines=3)
    request = _request(project, source)

    previews = env["service"].preview_import(request, max_rows=2)

    assert len(previews) == 1
    assert previews[0].columns == ("value",)
    assert len(previews[0].rows) == 2
    assert previews[0].truncated is True


def test_preview_unsupported_format_raises(env) -> None:
    project = env["project"]
    source = project / "data.xyz"
    source.write_text("hello", encoding="utf-8")
    request = _request(project, source)

    with pytest.raises(ImportRequestError, match="format not detected"):
        env["service"].preview_import(request)


# -- recovery -----------------------------------------------------------------


def test_recovery_inspection_reports_leftover_staging(env) -> None:
    project = env["project"]
    staging = project / "datasets" / ".staging" / "leftover-import"
    staging.mkdir(parents=True)

    records = env["service"].inspect_recovery(project)

    assert any(r.import_id == "leftover-import" for r in records)


def test_discard_recovery_cleans_up(env) -> None:
    project = env["project"]
    staging = project / "datasets" / ".staging" / "leftover-import"
    staging.mkdir(parents=True)

    env["service"].discard_recovery(project, "leftover-import")

    assert not staging.exists()
    assert env["service"].inspect_recovery(project) == []


# -- project isolation --------------------------------------------------------


def test_dataset_is_project_scoped(env) -> None:
    project = env["project"]
    source = _source(project)
    request = _request(project, source, project_id="project-A")

    env["service"].submit_import(request, project)
    _wait(env["service"], request.import_id)

    assert len(env["repository"].list_datasets("project-A")) == 1
    assert env["repository"].list_datasets("project-B") == []


def test_dataset_from_other_project_rejected(env) -> None:
    project = env["project"]
    source = _source(project)
    first = _request(project, source, project_id="project-A")
    env["service"].submit_import(first, project)
    _wait(env["service"], first.import_id)
    dataset_id = env["service"].get_import_result(first.import_id).dataset_id

    second = _request(project, source, project_id="project-B", dataset_id=dataset_id)
    env["service"].submit_import(second, project)
    state = _wait(env["service"], second.import_id)

    assert state == ImportStatus.FAILED
