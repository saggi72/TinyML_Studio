"""Unit tests for import domain models (M04)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.core.exceptions import ImportRequestError
from tinyml.domain.dataset.dataset import DatasetType
from tinyml.domain.importing import (
    ImportJob,
    ImportRequest,
    ImportResult,
    ImportStage,
    ImportStatus,
    validate_transition,
)


def _request(tmp_path: Path, **overrides) -> ImportRequest:  # noqa: ANN003
    source = tmp_path / "data.testdata"
    source.write_text("a\nb\n", encoding="utf-8")
    data = {
        "project_id": "project-1",
        "source_files": (source,),
        "dataset_name": "Demo",
    }
    data.update(overrides)
    return ImportRequest(**data)


# -- ImportRequest ------------------------------------------------------------


def test_request_defaults(tmp_path: Path) -> None:
    request = _request(tmp_path)

    assert request.import_id
    assert request.dataset_type == DatasetType.UNKNOWN
    assert request.requested_by == "user"
    assert request.created_at.tzinfo is not None


def test_request_rejects_empty_project(tmp_path: Path) -> None:
    with pytest.raises(ImportRequestError, match="project_id"):
        _request(tmp_path, project_id="  ")


def test_request_rejects_empty_name(tmp_path: Path) -> None:
    with pytest.raises(ImportRequestError, match="dataset_name"):
        _request(tmp_path, dataset_name="")


def test_request_rejects_no_files(tmp_path: Path) -> None:
    with pytest.raises(ImportRequestError, match="at least one source file"):
        _request(tmp_path, source_files=())


def test_request_rejects_non_path_sources(tmp_path: Path) -> None:
    with pytest.raises(ImportRequestError, match="pathlib.Path"):
        _request(tmp_path, source_files=("not-a-path",))


def test_request_rejects_empty_dataset_id(tmp_path: Path) -> None:
    with pytest.raises(ImportRequestError, match="dataset_id"):
        _request(tmp_path, dataset_id=" ")


def test_request_rejects_non_mapping_options(tmp_path: Path) -> None:
    with pytest.raises(ImportRequestError, match="mappings"):
        _request(tmp_path, import_options=[])


# -- State machine ------------------------------------------------------------


def test_valid_transitions() -> None:
    validate_transition(ImportStatus.PENDING, ImportStatus.INSPECTING)
    validate_transition(ImportStatus.INSPECTING, ImportStatus.READY)
    validate_transition(ImportStatus.READY, ImportStatus.IMPORTING)
    validate_transition(ImportStatus.IMPORTING, ImportStatus.COMMITTING)
    validate_transition(ImportStatus.COMMITTING, ImportStatus.COMPLETED)


def test_invalid_transition_rejected() -> None:
    with pytest.raises(ImportRequestError, match="Invalid import status transition"):
        validate_transition(ImportStatus.PENDING, ImportStatus.COMPLETED)


def test_terminal_state_cannot_transition() -> None:
    for terminal in (ImportStatus.COMPLETED, ImportStatus.FAILED, ImportStatus.CANCELLED):
        with pytest.raises(ImportRequestError, match="Terminal import status"):
            validate_transition(terminal, ImportStatus.INSPECTING)


def test_terminal_flags() -> None:
    assert ImportStatus.COMPLETED.is_terminal
    assert ImportStatus.FAILED.is_terminal
    assert ImportStatus.CANCELLED.is_terminal
    assert not ImportStatus.IMPORTING.is_terminal


# -- ImportJob ----------------------------------------------------------------


def test_job_defaults() -> None:
    job = ImportJob(import_id="i1")

    assert job.state == ImportStatus.PENDING
    assert job.progress == 0.0
    assert job.job_id
    assert job.created_at.tzinfo is not None


def test_job_rejects_empty_import_id() -> None:
    with pytest.raises(ImportRequestError, match="import_id"):
        ImportJob(import_id="")


def test_job_transition_sets_timestamps() -> None:
    job = ImportJob(import_id="i1")
    job.transition(ImportStatus.INSPECTING)
    job.transition(ImportStatus.READY)
    job.transition(ImportStatus.IMPORTING)

    assert job.started_at is not None

    job.transition(ImportStatus.COMMITTING)
    job.transition(ImportStatus.COMPLETED)

    assert job.completed_at is not None


def test_job_progress_is_monotonic() -> None:
    job = ImportJob(import_id="i1")

    job.set_progress(50.0)
    job.set_progress(30.0)

    assert job.progress == 50.0


def test_job_progress_clamped() -> None:
    job = ImportJob(import_id="i1")

    job.set_progress(-10.0)
    assert job.progress == 0.0

    job.set_progress(150.0)
    assert job.progress == 99.0  # 100 reserved for COMPLETED


def test_job_progress_100_only_when_completed() -> None:
    job = ImportJob(import_id="i1")
    job.transition(ImportStatus.INSPECTING)
    job.transition(ImportStatus.READY)
    job.transition(ImportStatus.IMPORTING)
    job.transition(ImportStatus.COMMITTING)
    job.transition(ImportStatus.COMPLETED)

    job.set_progress(100.0)

    assert job.progress == 100.0


def test_job_progress_rejects_non_numeric() -> None:
    job = ImportJob(import_id="i1")

    with pytest.raises(ImportRequestError, match="numeric"):
        job.set_progress("50")  # type: ignore[arg-type]


def test_job_cancellation_request() -> None:
    job = ImportJob(import_id="i1")
    job.transition(ImportStatus.INSPECTING)

    assert job.request_cancellation() is True
    assert job.state == ImportStatus.CANCELLING
    assert job.cancellation_requested is True


def test_job_cancellation_rejected_in_committing() -> None:
    job = ImportJob(import_id="i1")
    job.transition(ImportStatus.INSPECTING)
    job.transition(ImportStatus.READY)
    job.transition(ImportStatus.IMPORTING)
    job.transition(ImportStatus.COMMITTING)

    assert job.request_cancellation() is False
    assert job.state == ImportStatus.COMMITTING


def test_job_cancellation_rejected_when_terminal() -> None:
    job = ImportJob(import_id="i1")
    job.transition(ImportStatus.FAILED)

    assert job.request_cancellation() is False


def test_job_stage_tracking() -> None:
    job = ImportJob(import_id="i1")

    job.set_progress(25.0, ImportStage.FORMAT_DETECTION)

    assert job.current_stage == ImportStage.FORMAT_DETECTION


# -- ImportResult -------------------------------------------------------------


def test_result_completed_requires_dataset() -> None:
    with pytest.raises(ImportRequestError, match="must reference a dataset"):
        ImportResult(import_id="i1", status=ImportStatus.COMPLETED)


def test_result_completed_with_dataset() -> None:
    result = ImportResult(import_id="i1", status=ImportStatus.COMPLETED, dataset_id="d1")

    assert result.dataset_id == "d1"


def test_result_rejects_negative_duration() -> None:
    with pytest.raises(ImportRequestError, match="duration"):
        ImportResult(import_id="i1", status=ImportStatus.FAILED, duration_seconds=-1)


def test_result_rejects_empty_import_id() -> None:
    with pytest.raises(ImportRequestError, match="import_id"):
        ImportResult(import_id="", status=ImportStatus.FAILED)
