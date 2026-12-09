"""Import result and recovery record domain models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from tinyml.core.exceptions import ImportRequestError
from tinyml.domain.importing.status import ImportStatus


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class ImportResult:
    """Outcome of an import job."""

    import_id: str
    status: ImportStatus
    dataset_id: str | None = None
    version_id: str | None = None
    imported_files: tuple[str, ...] = ()
    rejected_files: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    duration_seconds: float | None = None
    completed_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.import_id, str) or not self.import_id.strip():
            raise ImportRequestError(
                "Import result requires a non-empty import_id",
                code="IMPORT_RESULT_INVALID",
            )
        if not isinstance(self.status, ImportStatus):
            raise ImportRequestError(
                "Import result status must be an ImportStatus",
                code="IMPORT_RESULT_INVALID",
            )
        if self.status == ImportStatus.COMPLETED and not self.dataset_id:
            raise ImportRequestError(
                "A COMPLETED import result must reference a dataset",
                code="IMPORT_RESULT_INVALID",
            )
        if self.duration_seconds is not None and self.duration_seconds < 0:
            raise ImportRequestError(
                "Import duration must not be negative",
                code="IMPORT_RESULT_INVALID",
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "import_id": self.import_id,
            "status": self.status.value,
            "dataset_id": self.dataset_id,
            "version_id": self.version_id,
            "imported_files": list(self.imported_files),
            "rejected_files": list(self.rejected_files),
            "warnings": list(self.warnings),
            "errors": list(self.errors),
            "duration_seconds": self.duration_seconds,
            "completed_at": self.completed_at.isoformat(),
        }


@dataclass(frozen=True)
class RecoveryRecord:
    """Information preserved when an import is interrupted or fails during commit.

    ``recoverable`` is ``True`` when a dataset/version row was persisted but storage
    finalization did not complete, so a later recovery pass can finish or roll back.
    """

    import_id: str
    project_id: str
    dataset_id: str | None
    version_id: str | None
    version_number: int | None
    staging_path: str | None
    stage: str
    recoverable: bool
    reason: str
    created_at: datetime = field(default_factory=_utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "import_id": self.import_id,
            "project_id": self.project_id,
            "dataset_id": self.dataset_id,
            "version_id": self.version_id,
            "version_number": self.version_number,
            "staging_path": self.staging_path,
            "stage": self.stage,
            "recoverable": self.recoverable,
            "reason": self.reason,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RecoveryRecord:
        return cls(
            import_id=data["import_id"],
            project_id=data["project_id"],
            dataset_id=data.get("dataset_id"),
            version_id=data.get("version_id"),
            version_number=data.get("version_number"),
            staging_path=data.get("staging_path"),
            stage=data["stage"],
            recoverable=bool(data["recoverable"]),
            reason=data.get("reason", ""),
            created_at=datetime.fromisoformat(data["created_at"]),
        )
