"""Project repository contract (implemented in the infrastructure layer)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from tinyml.domain.project.project import Project


class ProjectRepository(ABC):
    """Persistence contract for projects.

    Implementations must:

    - Write metadata atomically (no partially written ``project.json``).
    - Validate schema version on load and raise :class:`ProjectError` on corruption.
    - Never overwrite an existing project directory without explicit confirmation.
    """

    @abstractmethod
    def create(self, project: Project, *, overwrite: bool = False) -> Project:
        """Persist a new project (directory + metadata)."""

    @abstractmethod
    def save(self, project: Project) -> Project:
        """Persist updated metadata for an existing project."""

    @abstractmethod
    def load(self, project_path: Path) -> Project:
        """Load and validate a project from disk."""

    @abstractmethod
    def exists(self, project_path: Path) -> bool:
        """Return ``True`` when ``project_path`` contains a valid project metadata file."""

    @abstractmethod
    def delete(self, project_path: Path) -> None:
        """Delete project metadata and directory (used by tests and explicit user action)."""
