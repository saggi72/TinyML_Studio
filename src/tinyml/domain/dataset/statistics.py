"""Dataset statistics domain model."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from tinyml.core.exceptions import DatasetError


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class DatasetStatistics:
    """Measured statistics of a dataset version.

    All numeric fields are ``None`` when not measured; they are never guessed.
    """

    row_count: int | None = None
    column_count: int | None = None
    missing_values: int | None = None
    computed_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        for name in ("row_count", "column_count", "missing_values"):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise DatasetError(
                    f"Statistic '{name}' must not be negative",
                    code="DATASET_INVALID",
                    context={"field": name},
                )

    def to_dict(self) -> dict[str, Any]:
        return {
            "row_count": self.row_count,
            "column_count": self.column_count,
            "missing_values": self.missing_values,
            "computed_at": self.computed_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DatasetStatistics:
        if not isinstance(data, dict):
            raise DatasetError("Dataset statistics must be a mapping", code="DATASET_INVALID")
        return cls(
            row_count=data.get("row_count"),
            column_count=data.get("column_count"),
            missing_values=data.get("missing_values"),
            computed_at=datetime.fromisoformat(data["computed_at"])
            if "computed_at" in data
            else _utc_now(),
        )
