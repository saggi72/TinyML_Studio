"""File-based project repository.

Project metadata is stored in ``project.json`` inside the project directory and written
atomically. Loading validates JSON structure, required fields and schema version.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from tinyml.core.exceptions import ProjectError
from tinyml.domain.project.project import (
    PROJECT_METADATA_FILE,
    PROJECT_SCHEMA_VERSION,
    PROJECT_SUBDIRECTORIES,
    Project,
    ProjectMetadata,
)
from tinyml.domain.project.repository import ProjectRepository
from tinyml.infrastructure.storage.atomic_file import atomic_write_json

REQUIRED_FIELDS = ("project_id", "project_name", "created_at", "updated_at")


class FileProjectRepository(ProjectRepository):
    """Project repository backed by the file system."""

    def create(self, project: Project, *, overwrite: bool = False) -> Project:
        path = project.project_path
        if path.exists() and any(path.iterdir()) and not overwrite:
            raise ProjectError(
                f"Project directory already exists and is not empty: {path}",
                code="PROJECT_EXISTS",
            )
        try:
            path.mkdir(parents=True, exist_ok=True)
            for sub in PROJECT_SUBDIRECTORIES:
                (path / sub).mkdir(exist_ok=True)
            atomic_write_json(project.metadata_file, project.metadata.to_dict())
        except OSError as exc:
            raise ProjectError(
                f"Failed to create project at {path}",
                code="PROJECT_CREATE_ERROR",
                context={"error": str(exc)},
            ) from exc
        return project

    def save(self, project: Project) -> Project:
        if not project.metadata_file.exists():
            raise ProjectError(
                f"Project metadata not found: {project.metadata_file}",
                code="PROJECT_NOT_FOUND",
            )
        try:
            atomic_write_json(project.metadata_file, project.metadata.to_dict())
        except OSError as exc:
            raise ProjectError(
                f"Failed to save project metadata: {project.metadata_file}",
                code="PROJECT_SAVE_ERROR",
                context={"error": str(exc)},
            ) from exc
        return project

    def load(self, project_path: Path) -> Project:
        metadata_file = project_path / PROJECT_METADATA_FILE
        if not metadata_file.exists():
            raise ProjectError(
                f"Not a TinyML Studio project (missing {PROJECT_METADATA_FILE}): {project_path}",
                code="PROJECT_NOT_FOUND",
            )
        try:
            data: Any = json.loads(metadata_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProjectError(
                f"Corrupted project metadata: {metadata_file}",
                code="PROJECT_CORRUPTED",
                context={"error": str(exc)},
            ) from exc

        if not isinstance(data, dict):
            raise ProjectError(
                "Project metadata root must be an object",
                code="PROJECT_INVALID",
            )
        missing = [field for field in REQUIRED_FIELDS if field not in data]
        if missing:
            raise ProjectError(
                f"Project metadata missing required fields: {', '.join(missing)}",
                code="PROJECT_INVALID",
                context={"missing": missing},
            )

        schema_version = int(data.get("schema_version", 0))
        if schema_version != PROJECT_SCHEMA_VERSION:
            raise ProjectError(
                f"Unsupported project schema version: {schema_version}",
                code="PROJECT_SCHEMA_UNSUPPORTED",
                context={"supported": PROJECT_SCHEMA_VERSION},
            )

        try:
            metadata = ProjectMetadata.from_dict(data)
        except (KeyError, ValueError, TypeError) as exc:
            raise ProjectError(
                "Invalid project metadata values",
                code="PROJECT_INVALID",
                context={"error": str(exc)},
            ) from exc
        return Project(metadata=metadata, project_path=project_path)

    def exists(self, project_path: Path) -> bool:
        return (project_path / PROJECT_METADATA_FILE).is_file()

    def delete(self, project_path: Path) -> None:
        if not project_path.exists():
            return
        try:
            shutil.rmtree(project_path)
        except OSError as exc:
            raise ProjectError(
                f"Failed to delete project: {project_path}",
                code="PROJECT_DELETE_ERROR",
                context={"error": str(exc)},
            ) from exc
