"""Project domain entity.

The project is the top-level container for all user work. Its metadata is persisted in
``project.json`` inside the project directory; the directory layout is fixed by the
specification (datasets, workflows, models, experiments, deployments, artifacts, logs).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PROJECT_SCHEMA_VERSION = 1

#: Sub-directories created inside every project.
PROJECT_SUBDIRECTORIES: tuple[str, ...] = (
    "config",
    "datasets",
    "workflows",
    "models",
    "experiments",
    "deployments",
    "artifacts",
    "logs",
)

PROJECT_METADATA_FILE = "project.json"


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class ProjectMetadata:
    """Persisted project metadata (contents of ``project.json``)."""

    project_id: str
    project_name: str
    description: str = ""
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    schema_version: int = PROJECT_SCHEMA_VERSION
    application_version: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "project_name": self.project_name,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "schema_version": self.schema_version,
            "application_version": self.application_version,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProjectMetadata:
        return cls(
            project_id=data["project_id"],
            project_name=data["project_name"],
            description=data.get("description", ""),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            schema_version=int(data.get("schema_version", PROJECT_SCHEMA_VERSION)),
            application_version=data.get("application_version", ""),
            metadata=data.get("metadata", {}),
        )


@dataclass
class Project:
    """Project entity: metadata plus its location on disk."""

    metadata: ProjectMetadata
    project_path: Path

    @classmethod
    def create(
        cls,
        project_path: Path,
        project_name: str,
        *,
        description: str = "",
        application_version: str = "",
    ) -> Project:
        """Build a new (not yet persisted) project entity."""
        metadata = ProjectMetadata(
            project_id=uuid.uuid4().hex,
            project_name=project_name,
            description=description,
            application_version=application_version,
        )
        return cls(metadata=metadata, project_path=project_path)

    @property
    def project_id(self) -> str:
        return self.metadata.project_id

    @property
    def project_name(self) -> str:
        return self.metadata.project_name

    @property
    def metadata_file(self) -> Path:
        return self.project_path / PROJECT_METADATA_FILE

    def subdirectory(self, name: str) -> Path:
        """Return the path of a standard project sub-directory."""
        return self.project_path / name
