"""Project use cases: create, open, save, close, rename, validate."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from tinyml import __version__
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import ProjectError
from tinyml.domain.project.project import Project
from tinyml.domain.project.repository import ProjectRepository
from tinyml.infrastructure.config.project_config_manager import ProjectConfigManager
from tinyml.infrastructure.config.schema import ProjectConfig


class ProjectManager:
    """Coordinates project lifecycle operations and publishes domain events."""

    def __init__(self, repository: ProjectRepository, event_bus: EventBus) -> None:
        self._repository = repository
        self._event_bus = event_bus
        self._current: Project | None = None

    @property
    def current_project(self) -> Project | None:
        return self._current

    def create(
        self,
        project_path: Path,
        project_name: str,
        *,
        description: str = "",
        overwrite: bool = False,
    ) -> Project:
        """Create and persist a new project, then make it the current project."""
        if not project_name.strip():
            raise ProjectError("Project name must not be empty", code="PROJECT_NAME_EMPTY")
        project = Project.create(
            project_path=project_path,
            project_name=project_name.strip(),
            description=description,
            application_version=__version__,
        )
        self._repository.create(project, overwrite=overwrite)
        # Write default project-scoped configuration alongside the project.
        ProjectConfigManager(project.project_path).save(ProjectConfig())
        self._current = project
        self._event_bus.emit(
            EventType.PROJECT_CREATED,
            {"project_id": project.project_id, "project_name": project.project_name},
            source="project_manager",
        )
        return project

    def open(self, project_path: Path) -> Project:
        """Load a project from disk and make it the current project."""
        project = self._repository.load(project_path)
        self._current = project
        self._event_bus.emit(
            EventType.PROJECT_OPENED,
            {"project_id": project.project_id, "project_name": project.project_name},
            source="project_manager",
        )
        return project

    def save(self) -> Project:
        """Persist the current project metadata."""
        project = self._require_current()
        project.metadata.updated_at = datetime.now(UTC)
        self._repository.save(project)
        self._event_bus.emit(
            EventType.PROJECT_SAVED,
            {"project_id": project.project_id, "project_name": project.project_name},
            source="project_manager",
        )
        return project

    def close(self) -> None:
        """Close the current project (does not delete it)."""
        project = self._require_current()
        self._current = None
        self._event_bus.emit(
            EventType.PROJECT_CLOSED,
            {"project_id": project.project_id, "project_name": project.project_name},
            source="project_manager",
        )

    def rename(self, new_name: str) -> Project:
        """Rename the current project and persist the change."""
        if not new_name.strip():
            raise ProjectError("Project name must not be empty", code="PROJECT_NAME_EMPTY")
        project = self._require_current()
        old_name = project.metadata.project_name
        project.metadata.project_name = new_name.strip()
        project.metadata.updated_at = datetime.now(UTC)
        self._repository.save(project)
        self._event_bus.emit(
            EventType.PROJECT_RENAMED,
            {
                "project_id": project.project_id,
                "old_name": old_name,
                "new_name": project.metadata.project_name,
            },
            source="project_manager",
        )
        return project

    def validate(self, project_path: Path) -> bool:
        """Return ``True`` when ``project_path`` contains a loadable project."""
        try:
            self._repository.load(project_path)
        except ProjectError:
            return False
        return True

    # -- project-scoped configuration -------------------------------------

    def load_config(self) -> ProjectConfig:
        """Load the configuration of the current project (defaults when absent)."""
        project = self._require_current()
        return ProjectConfigManager(project.project_path).load()

    def save_config(self, config: ProjectConfig) -> ProjectConfig:
        """Persist the configuration of the current project."""
        project = self._require_current()
        manager = ProjectConfigManager(project.project_path)
        manager.save(config)
        return config

    def _require_current(self) -> Project:
        if self._current is None:
            raise ProjectError("No project is currently open", code="NO_CURRENT_PROJECT")
        return self._current
