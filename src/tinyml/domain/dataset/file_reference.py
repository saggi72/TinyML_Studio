"""Dataset file reference domain model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tinyml.core.exceptions import DatasetError


@dataclass(frozen=True)
class DatasetFileReference:
    """Reference to a stored file belonging to a dataset version.

    ``relative_path`` is always relative to the version directory; absolute paths are
    rejected so references cannot escape the project storage root.
    """

    file_id: str
    relative_path: str
    format: str = "unknown"
    size_bytes: int | None = None
    checksum: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.file_id, str) or not self.file_id.strip():
            raise DatasetError(
                "File reference id must be a non-empty string",
                code="DATASET_INVALID",
            )
        if not isinstance(self.relative_path, str) or not self.relative_path.strip():
            raise DatasetError(
                "File reference path must be a non-empty string",
                code="DATASET_INVALID",
            )
        path = self.relative_path.replace("\\", "/")
        if path.startswith("/") or ":" in path.split("/")[0] or ".." in path.split("/"):
            raise DatasetError(
                "File reference path must be relative and must not contain '..'",
                code="DATASET_INVALID",
                context={"path": self.relative_path},
            )
        if self.size_bytes is not None and self.size_bytes < 0:
            raise DatasetError(
                "File size must not be negative",
                code="DATASET_INVALID",
                context={"field": "size_bytes"},
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_id": self.file_id,
            "relative_path": self.relative_path,
            "format": self.format,
            "size_bytes": self.size_bytes,
            "checksum": self.checksum,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DatasetFileReference:
        if not isinstance(data, dict):
            raise DatasetError("File reference must be a mapping", code="DATASET_INVALID")
        try:
            return cls(
                file_id=data["file_id"],
                relative_path=data["relative_path"],
                format=data.get("format", "unknown"),
                size_bytes=data.get("size_bytes"),
                checksum=data.get("checksum"),
            )
        except KeyError as exc:
            raise DatasetError(
                f"File reference missing required field: {exc}",
                code="DATASET_INVALID",
            ) from exc
