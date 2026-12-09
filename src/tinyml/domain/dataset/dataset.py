"""Dataset domain model.

A dataset is a project-scoped collection of data with an immutable version history.
Metadata never invents acquisition conditions, sampling rates, units or source
information: unknown values stay ``None``.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import DatasetError


def utc_now() -> datetime:
    return datetime.now(UTC)


class DatasetType(StrEnum):
    """Kind of data contained in a dataset."""

    TABULAR = "tabular"
    TIME_SERIES = "time_series"
    IMAGE = "image"
    ENGINEERING = "engineering"
    UNKNOWN = "unknown"


class DatasetLifecycle(StrEnum):
    """Lifecycle state of a dataset."""

    ACTIVE = "active"
    ARCHIVED = "archived"
    DELETED = "deleted"
    INVALID = "invalid"


def _require_non_empty(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DatasetError(
            f"Dataset field '{field_name}' must be a non-empty string",
            code="DATASET_INVALID",
            context={"field": field_name},
        )
    return value


@dataclass
class DatasetMetadata:
    """Descriptive metadata. Unknown acquisition facts stay ``None``."""

    source_information: str | None = None
    acquisition_conditions: dict[str, Any] | None = None
    sampling_rate_hz: float | None = None
    units: dict[str, str] | None = None
    notes: str = ""
    custom: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.sampling_rate_hz is not None and self.sampling_rate_hz <= 0:
            raise DatasetError(
                "Sampling rate must be positive when provided",
                code="DATASET_INVALID",
                context={"field": "sampling_rate_hz"},
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_information": self.source_information,
            "acquisition_conditions": self.acquisition_conditions,
            "sampling_rate_hz": self.sampling_rate_hz,
            "units": self.units,
            "notes": self.notes,
            "custom": self.custom,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> DatasetMetadata:
        data = data or {}
        if not isinstance(data, dict):
            raise DatasetError("Dataset metadata must be a mapping", code="DATASET_INVALID")
        return cls(
            source_information=data.get("source_information"),
            acquisition_conditions=data.get("acquisition_conditions"),
            sampling_rate_hz=data.get("sampling_rate_hz"),
            units=data.get("units"),
            notes=data.get("notes", ""),
            custom=data.get("custom", {}),
        )


@dataclass
class ValidationSummary:
    """Result of a dataset validation run."""

    is_valid: bool
    issue_count: int = 0
    issues: list[str] = field(default_factory=list)
    validated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if self.issue_count < 0:
            raise DatasetError(
                "Validation issue count must not be negative",
                code="DATASET_INVALID",
                context={"field": "issue_count"},
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "issue_count": self.issue_count,
            "issues": self.issues,
            "validated_at": self.validated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ValidationSummary:
        return cls(
            is_valid=bool(data["is_valid"]),
            issue_count=int(data.get("issue_count", 0)),
            issues=list(data.get("issues", [])),
            validated_at=datetime.fromisoformat(data["validated_at"]),
        )


@dataclass
class Dataset:
    """Dataset entity: identity, lifecycle and descriptive metadata.

    Version content lives in :class:`~tinyml.domain.dataset.version.DatasetVersion`.
    """

    dataset_id: str
    project_id: str
    name: str
    dataset_type: DatasetType = DatasetType.UNKNOWN
    lifecycle: DatasetLifecycle = DatasetLifecycle.ACTIVE
    description: str = ""
    metadata: DatasetMetadata = field(default_factory=DatasetMetadata)
    current_version: int | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        _require_non_empty(self.dataset_id, "dataset_id")
        _require_non_empty(self.project_id, "project_id")
        _require_non_empty(self.name, "name")
        if self.current_version is not None and self.current_version < 1:
            raise DatasetError(
                "Current version must be >= 1 when set",
                code="DATASET_INVALID",
                context={"field": "current_version"},
            )

    @classmethod
    def create(
        cls,
        project_id: str,
        name: str,
        *,
        dataset_type: DatasetType = DatasetType.UNKNOWN,
        description: str = "",
        metadata: DatasetMetadata | None = None,
    ) -> Dataset:
        """Build a new (not yet persisted) dataset entity."""
        return cls(
            dataset_id=uuid.uuid4().hex,
            project_id=project_id,
            name=name,
            dataset_type=dataset_type,
            description=description,
            metadata=metadata or DatasetMetadata(),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_id": self.dataset_id,
            "project_id": self.project_id,
            "name": self.name,
            "dataset_type": self.dataset_type.value,
            "lifecycle": self.lifecycle.value,
            "description": self.description,
            "metadata": self.metadata.to_dict(),
            "current_version": self.current_version,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Dataset:
        if not isinstance(data, dict):
            raise DatasetError("Dataset must be a mapping", code="DATASET_INVALID")
        try:
            return cls(
                dataset_id=data["dataset_id"],
                project_id=data["project_id"],
                name=data["name"],
                dataset_type=DatasetType(data.get("dataset_type", DatasetType.UNKNOWN.value)),
                lifecycle=DatasetLifecycle(data.get("lifecycle", DatasetLifecycle.ACTIVE.value)),
                description=data.get("description", ""),
                metadata=DatasetMetadata.from_dict(data.get("metadata")),
                current_version=data.get("current_version"),
                created_at=datetime.fromisoformat(data["created_at"]),
                updated_at=datetime.fromisoformat(data["updated_at"]),
            )
        except KeyError as exc:
            raise DatasetError(
                f"Dataset missing required field: {exc}",
                code="DATASET_INVALID",
            ) from exc
        except ValueError as exc:
            raise DatasetError(
                "Invalid dataset field value",
                code="DATASET_INVALID",
                context={"error": str(exc)},
            ) from exc
