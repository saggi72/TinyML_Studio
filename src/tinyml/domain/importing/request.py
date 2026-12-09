"""Import request domain model."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tinyml.core.exceptions import ImportRequestError
from tinyml.domain.dataset.dataset import DatasetType


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class ImportRequest:
    """A request to import one or more source files into a dataset.

    Validation happens at construction time so an invalid request can never enter the
    pipeline. Missing acquisition metadata is never inferred.
    """

    project_id: str
    source_files: tuple[Path, ...]
    dataset_name: str
    import_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    dataset_id: str | None = None
    dataset_description: str = ""
    dataset_type: DatasetType = DatasetType.UNKNOWN
    import_options: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    requested_by: str = "user"

    def __post_init__(self) -> None:
        if not isinstance(self.project_id, str) or not self.project_id.strip():
            raise ImportRequestError(
                "Import request requires a non-empty project_id",
                code="IMPORT_REQUEST_INVALID",
                context={"field": "project_id"},
            )
        if not isinstance(self.dataset_name, str) or not self.dataset_name.strip():
            raise ImportRequestError(
                "Import request requires a non-empty dataset_name",
                code="IMPORT_REQUEST_INVALID",
                context={"field": "dataset_name"},
            )
        if not isinstance(self.source_files, tuple) or not self.source_files:
            raise ImportRequestError(
                "Import request requires at least one source file",
                code="IMPORT_REQUEST_INVALID",
                context={"field": "source_files"},
            )
        for path in self.source_files:
            if not isinstance(path, Path):
                raise ImportRequestError(
                    "Source files must be pathlib.Path instances",
                    code="IMPORT_REQUEST_INVALID",
                    context={"field": "source_files"},
                )
        if self.dataset_id is not None and (
            not isinstance(self.dataset_id, str) or not self.dataset_id.strip()
        ):
            raise ImportRequestError(
                "dataset_id must be a non-empty string when provided",
                code="IMPORT_REQUEST_INVALID",
                context={"field": "dataset_id"},
            )
        if not isinstance(self.import_options, dict) or not isinstance(self.metadata, dict):
            raise ImportRequestError(
                "import_options and metadata must be mappings",
                code="IMPORT_REQUEST_INVALID",
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "import_id": self.import_id,
            "project_id": self.project_id,
            "dataset_id": self.dataset_id,
            "source_files": [str(p) for p in self.source_files],
            "dataset_name": self.dataset_name,
            "dataset_description": self.dataset_description,
            "dataset_type": self.dataset_type.value,
            "import_options": self.import_options,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "requested_by": self.requested_by,
        }
