"""Dataset reference: a pointer to dataset content stored in the project."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tinyml.core.exceptions import DatasetError


@dataclass(frozen=True)
class DatasetReference:
    """Immutable reference to a dataset inside a project.

    The dataset content itself lives in the project ``datasets/`` directory; this object
    only carries identity and descriptive metadata. It is a lightweight pointer used by
    workflows and other references — it is **not** a Dataset entity.
    """

    dataset_id: str
    name: str
    relative_path: str
    format: str = "unknown"
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("dataset_id", "name", "relative_path"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise DatasetError(
                    f"Dataset reference field '{name}' must be a non-empty string",
                    code="DATASET_INVALID",
                    context={"field": name},
                )

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_id": self.dataset_id,
            "name": self.name,
            "relative_path": self.relative_path,
            "format": self.format,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DatasetReference:
        if not isinstance(data, dict):
            raise DatasetError("Dataset reference must be a mapping", code="DATASET_INVALID")
        try:
            return cls(
                dataset_id=data["dataset_id"],
                name=data["name"],
                relative_path=data["relative_path"],
                format=data.get("format", "unknown"),
                metadata=data.get("metadata", {}),
            )
        except KeyError as exc:
            raise DatasetError(
                f"Dataset reference missing required field: {exc}",
                code="DATASET_INVALID",
            ) from exc
