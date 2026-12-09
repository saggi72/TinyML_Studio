"""Dataset schema domain model: columns, roles and data types."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import DatasetError


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ColumnDataType(StrEnum):
    """Physical/logical type of a dataset column."""

    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    STRING = "string"
    DATETIME = "datetime"
    CATEGORY = "category"
    IMAGE_REFERENCE = "image_reference"
    UNKNOWN = "unknown"


class ColumnRole(StrEnum):
    """Semantic role of a dataset column."""

    FEATURE = "feature"
    TARGET = "target"
    TIMESTAMP = "timestamp"
    ID = "id"
    IGNORE = "ignore"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class DatasetColumn:
    """One column of a dataset schema."""

    name: str
    data_type: ColumnDataType = ColumnDataType.UNKNOWN
    nullable: bool = True
    unit: str | None = None
    description: str = ""
    role: ColumnRole = ColumnRole.UNKNOWN
    missing_count: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise DatasetError(
                "Column name must be a non-empty string",
                code="DATASET_INVALID",
                context={"field": "name"},
            )
        if self.missing_count is not None and self.missing_count < 0:
            raise DatasetError(
                "Column missing count must not be negative",
                code="DATASET_INVALID",
                context={"field": "missing_count"},
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "data_type": self.data_type.value,
            "nullable": self.nullable,
            "unit": self.unit,
            "description": self.description,
            "role": self.role.value,
            "missing_count": self.missing_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DatasetColumn:
        if not isinstance(data, dict):
            raise DatasetError("Dataset column must be a mapping", code="DATASET_INVALID")
        try:
            return cls(
                name=data["name"],
                data_type=ColumnDataType(data.get("data_type", ColumnDataType.UNKNOWN.value)),
                nullable=bool(data.get("nullable", True)),
                unit=data.get("unit"),
                description=data.get("description", ""),
                role=ColumnRole(data.get("role", ColumnRole.UNKNOWN.value)),
                missing_count=data.get("missing_count"),
            )
        except KeyError as exc:
            raise DatasetError(
                f"Dataset column missing required field: {exc}",
                code="DATASET_INVALID",
            ) from exc
        except ValueError as exc:
            raise DatasetError(
                "Invalid dataset column value",
                code="DATASET_INVALID",
                context={"error": str(exc)},
            ) from exc


@dataclass
class DatasetSchema:
    """Snapshot of a dataset's column structure."""

    schema_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    columns: list[DatasetColumn] = field(default_factory=list)
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.schema_id, str) or not self.schema_id.strip():
            raise DatasetError("Schema id must be a non-empty string", code="DATASET_INVALID")
        names = [c.name for c in self.columns]
        duplicates = {n for n in names if names.count(n) > 1}
        if duplicates:
            raise DatasetError(
                f"Duplicate column names: {', '.join(sorted(duplicates))}",
                code="DATASET_INVALID",
                context={"duplicates": sorted(duplicates)},
            )

    def column(self, name: str) -> DatasetColumn | None:
        return next((c for c in self.columns if c.name == name), None)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_id": self.schema_id,
            "columns": [c.to_dict() for c in self.columns],
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DatasetSchema:
        if not isinstance(data, dict):
            raise DatasetError("Dataset schema must be a mapping", code="DATASET_INVALID")
        return cls(
            schema_id=data.get("schema_id", uuid.uuid4().hex),
            columns=[DatasetColumn.from_dict(c) for c in data.get("columns", [])],
            created_at=datetime.fromisoformat(data["created_at"])
            if "created_at" in data
            else _utc_now(),
        )
