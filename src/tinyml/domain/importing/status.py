"""Import status, stages and state transition rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from tinyml.core.exceptions import ImportRequestError


def utc_now() -> datetime:
    return datetime.now(UTC)


class ImportStatus(StrEnum):
    """Lifecycle status of an import job."""

    PENDING = "PENDING"
    INSPECTING = "INSPECTING"
    READY = "READY"
    IMPORTING = "IMPORTING"
    COMMITTING = "COMMITTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLING = "CANCELLING"
    CANCELLED = "CANCELLED"

    @property
    def is_terminal(self) -> bool:
        return self in (ImportStatus.COMPLETED, ImportStatus.FAILED, ImportStatus.CANCELLED)


#: Allowed transitions. Terminal states have no outgoing transitions.
VALID_TRANSITIONS: dict[ImportStatus, frozenset[ImportStatus]] = {
    ImportStatus.PENDING: frozenset(
        {ImportStatus.INSPECTING, ImportStatus.CANCELLING, ImportStatus.FAILED}
    ),
    ImportStatus.INSPECTING: frozenset(
        {ImportStatus.READY, ImportStatus.FAILED, ImportStatus.CANCELLING}
    ),
    ImportStatus.READY: frozenset(
        {ImportStatus.IMPORTING, ImportStatus.FAILED, ImportStatus.CANCELLING}
    ),
    ImportStatus.IMPORTING: frozenset(
        {ImportStatus.COMMITTING, ImportStatus.FAILED, ImportStatus.CANCELLING}
    ),
    ImportStatus.COMMITTING: frozenset({ImportStatus.COMPLETED, ImportStatus.FAILED}),
    ImportStatus.CANCELLING: frozenset({ImportStatus.CANCELLED, ImportStatus.FAILED}),
    ImportStatus.COMPLETED: frozenset(),
    ImportStatus.FAILED: frozenset(),
    ImportStatus.CANCELLED: frozenset(),
}


def validate_transition(current: ImportStatus, target: ImportStatus) -> None:
    """Raise when ``current -> target`` is not an allowed transition."""
    if current.is_terminal:
        raise ImportRequestError(
            f"Terminal import status {current.value} cannot transition to {target.value}",
            code="IMPORT_TERMINAL_STATE",
            context={"current": current.value, "target": target.value},
        )
    if target not in VALID_TRANSITIONS[current]:
        raise ImportRequestError(
            f"Invalid import status transition: {current.value} -> {target.value}",
            code="IMPORT_INVALID_TRANSITION",
            context={
                "current": current.value,
                "target": target.value,
                "allowed": sorted(s.value for s in VALID_TRANSITIONS[current]),
            },
        )


class ImportStage(StrEnum):
    """Pipeline stages, in execution order."""

    REQUEST_VALIDATION = "REQUEST_VALIDATION"
    SOURCE_INSPECTION = "SOURCE_INSPECTION"
    FORMAT_DETECTION = "FORMAT_DETECTION"
    ADAPTER_RESOLUTION = "ADAPTER_RESOLUTION"
    DATASET_PREPARATION = "DATASET_PREPARATION"
    IMPORT_EXECUTION = "IMPORT_EXECUTION"
    ARTIFACT_VERIFICATION = "ARTIFACT_VERIFICATION"
    METADATA_COMMIT = "METADATA_COMMIT"
    STORAGE_FINALIZATION = "STORAGE_FINALIZATION"
    COMPLETION = "COMPLETION"


#: Ordered pipeline stages.
PIPELINE_STAGES: tuple[ImportStage, ...] = tuple(ImportStage)


@dataclass
class StageRecord:
    """Timing and outcome of one pipeline stage."""

    stage: ImportStage
    started_at: datetime = field(default_factory=utc_now)
    finished_at: datetime | None = None
    error: str | None = None

    def finish(self, error: str | None = None) -> None:
        self.finished_at = utc_now()
        self.error = error

    @property
    def duration_seconds(self) -> float | None:
        if self.finished_at is None:
            return None
        return (self.finished_at - self.started_at).total_seconds()

    def to_dict(self) -> dict:
        return {
            "stage": self.stage.value,
            "started_at": self.started_at.isoformat(),
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "error": self.error,
            "duration_seconds": self.duration_seconds,
        }
