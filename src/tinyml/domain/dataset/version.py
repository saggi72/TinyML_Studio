"""Dataset version domain model.

Versions are immutable snapshots: identity, number, parent link, file references,
schema snapshot, metadata snapshot and content checksum.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from tinyml.core.exceptions import DatasetError
from tinyml.domain.dataset.dataset import DatasetMetadata, ValidationSummary
from tinyml.domain.dataset.file_reference import DatasetFileReference
from tinyml.domain.dataset.schema import DatasetSchema
from tinyml.domain.dataset.statistics import DatasetStatistics


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class DatasetVersion:
    """Immutable dataset version snapshot."""

    version_id: str
    dataset_id: str
    version_number: int
    content_checksum: str
    metadata_snapshot: DatasetMetadata = field(default_factory=DatasetMetadata)
    schema_snapshot: DatasetSchema | None = None
    parent_version_number: int | None = None
    file_references: tuple[DatasetFileReference, ...] = ()
    statistics: DatasetStatistics | None = None
    validation_summary: ValidationSummary | None = None
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.version_id, str) or not self.version_id.strip():
            raise DatasetError("Version id must be a non-empty string", code="DATASET_INVALID")
        if not isinstance(self.dataset_id, str) or not self.dataset_id.strip():
            raise DatasetError(
                "Version dataset id must be a non-empty string",
                code="DATASET_INVALID",
            )
        if not isinstance(self.version_number, int) or self.version_number < 1:
            raise DatasetError(
                "Version number must be an integer >= 1",
                code="DATASET_INVALID",
                context={"field": "version_number"},
            )
        if self.parent_version_number is not None:
            if self.parent_version_number < 1:
                raise DatasetError(
                    "Parent version number must be >= 1",
                    code="DATASET_INVALID",
                    context={"field": "parent_version_number"},
                )
            if self.parent_version_number >= self.version_number:
                raise DatasetError(
                    "Parent version number must be lower than the version number",
                    code="DATASET_INVALID",
                    context={
                        "parent": self.parent_version_number,
                        "version": self.version_number,
                    },
                )
        if not isinstance(self.content_checksum, str) or not self.content_checksum.strip():
            raise DatasetError(
                "Content checksum must be a non-empty string",
                code="DATASET_INVALID",
                context={"field": "content_checksum"},
            )

    @classmethod
    def create(
        cls,
        dataset_id: str,
        version_number: int,
        content_checksum: str,
        *,
        metadata_snapshot: DatasetMetadata | None = None,
        schema_snapshot: DatasetSchema | None = None,
        parent_version_number: int | None = None,
        file_references: tuple[DatasetFileReference, ...] = (),
        statistics: DatasetStatistics | None = None,
        validation_summary: ValidationSummary | None = None,
    ) -> DatasetVersion:
        """Build a new (not yet persisted) version snapshot."""
        return cls(
            version_id=uuid.uuid4().hex,
            dataset_id=dataset_id,
            version_number=version_number,
            content_checksum=content_checksum,
            metadata_snapshot=metadata_snapshot or DatasetMetadata(),
            schema_snapshot=schema_snapshot,
            parent_version_number=parent_version_number,
            file_references=file_references,
            statistics=statistics,
            validation_summary=validation_summary,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "version_id": self.version_id,
            "dataset_id": self.dataset_id,
            "version_number": self.version_number,
            "content_checksum": self.content_checksum,
            "metadata_snapshot": self.metadata_snapshot.to_dict(),
            "schema_snapshot": self.schema_snapshot.to_dict() if self.schema_snapshot else None,
            "parent_version_number": self.parent_version_number,
            "file_references": [f.to_dict() for f in self.file_references],
            "statistics": self.statistics.to_dict() if self.statistics else None,
            "validation_summary": (
                self.validation_summary.to_dict() if self.validation_summary else None
            ),
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DatasetVersion:
        if not isinstance(data, dict):
            raise DatasetError("Dataset version must be a mapping", code="DATASET_INVALID")
        try:
            return cls(
                version_id=data["version_id"],
                dataset_id=data["dataset_id"],
                version_number=int(data["version_number"]),
                content_checksum=data["content_checksum"],
                metadata_snapshot=DatasetMetadata.from_dict(data.get("metadata_snapshot")),
                schema_snapshot=(
                    DatasetSchema.from_dict(data["schema_snapshot"])
                    if data.get("schema_snapshot")
                    else None
                ),
                parent_version_number=data.get("parent_version_number"),
                file_references=tuple(
                    DatasetFileReference.from_dict(f) for f in data.get("file_references", [])
                ),
                statistics=(
                    DatasetStatistics.from_dict(data["statistics"])
                    if data.get("statistics")
                    else None
                ),
                validation_summary=(
                    ValidationSummary.from_dict(data["validation_summary"])
                    if data.get("validation_summary")
                    else None
                ),
                created_at=datetime.fromisoformat(data["created_at"]),
            )
        except KeyError as exc:
            raise DatasetError(
                f"Dataset version missing required field: {exc}",
                code="DATASET_INVALID",
            ) from exc
        except ValueError as exc:
            raise DatasetError(
                "Invalid dataset version value",
                code="DATASET_INVALID",
                context={"error": str(exc)},
            ) from exc
