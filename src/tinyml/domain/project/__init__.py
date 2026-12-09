"""Project domain entity and repository contract."""

from tinyml.domain.project.project import PROJECT_SCHEMA_VERSION, Project, ProjectMetadata
from tinyml.domain.project.repository import ProjectRepository

__all__ = ["PROJECT_SCHEMA_VERSION", "Project", "ProjectMetadata", "ProjectRepository"]
