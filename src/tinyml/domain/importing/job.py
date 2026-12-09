"""Import job domain model with state machine and monotonic progress."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from tinyml.core.exceptions import ImportRequestError
from tinyml.domain.importing.status import ImportStage, ImportStatus, validate_transition


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class ImportJob:
    """Tracks one import execution.

    Progress is 0–100, monotonic, and never reaches 100 before the import is committed.
    """

    import_id: str
    job_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    state: ImportStatus = ImportStatus.PENDING
    progress: float = 0.0
    current_stage: ImportStage | None = None
    created_at: datetime = field(default_factory=_utc_now)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None
    cancellation_requested: bool = False
    task_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.import_id, str) or not self.import_id.strip():
            raise ImportRequestError(
                "Import job requires a non-empty import_id",
                code="IMPORT_JOB_INVALID",
            )

    # -- state machine ----------------------------------------------------

    def transition(self, target: ImportStatus) -> None:
        """Move to ``target``, validating the transition."""
        validate_transition(self.state, target)
        self.state = target
        if target == ImportStatus.IMPORTING and self.started_at is None:
            self.started_at = _utc_now()
        if target.is_terminal:
            self.completed_at = _utc_now()

    def request_cancellation(self) -> bool:
        """Request cooperative cancellation. Returns ``False`` when not possible."""
        if self.state.is_terminal or self.state == ImportStatus.COMMITTING:
            return False
        self.cancellation_requested = True
        if self.state != ImportStatus.CANCELLING:
            self.transition(ImportStatus.CANCELLING)
        return True

    # -- progress ---------------------------------------------------------

    def set_progress(self, value: float, stage: ImportStage | None = None) -> None:
        """Set progress in 0–100. Values are clamped and never decrease."""
        if not isinstance(value, (int, float)):
            raise ImportRequestError("Progress must be numeric", code="IMPORT_JOB_INVALID")
        clamped = min(max(float(value), 0.0), 100.0)
        if clamped < self.progress:
            clamped = self.progress
        if clamped >= 100.0 and self.state != ImportStatus.COMPLETED:
            # 100% is reserved for a committed import.
            clamped = 99.0
        self.progress = clamped
        if stage is not None:
            self.current_stage = stage

    @property
    def is_terminal(self) -> bool:
        return self.state.is_terminal
