"""Unit tests for the project manager use cases."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.application.project.project_manager import ProjectManager
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import ProjectError
from tinyml.infrastructure.repositories.project_repository import FileProjectRepository


@pytest.fixture()
def manager() -> ProjectManager:
    return ProjectManager(FileProjectRepository(), EventBus())


def test_create_sets_current_project(manager: ProjectManager, project_dir: Path) -> None:
    project = manager.create(project_dir, "Demo")

    assert manager.current_project is project
    assert project.project_name == "Demo"


def test_create_empty_name_rejected(manager: ProjectManager, project_dir: Path) -> None:
    with pytest.raises(ProjectError, match="must not be empty"):
        manager.create(project_dir, "   ")


def test_open_save_close_cycle(manager: ProjectManager, project_dir: Path) -> None:
    manager.create(project_dir, "Demo")
    manager.close()
    assert manager.current_project is None

    opened = manager.open(project_dir)
    assert opened.project_name == "Demo"

    manager.rename("Renamed")
    manager.save()

    manager.close()
    reopened = manager.open(project_dir)
    assert reopened.project_name == "Renamed"


def test_save_without_project_raises(manager: ProjectManager) -> None:
    with pytest.raises(ProjectError, match="No project is currently open"):
        manager.save()


def test_rename_without_project_raises(manager: ProjectManager) -> None:
    with pytest.raises(ProjectError, match="No project is currently open"):
        manager.rename("X")


def test_validate(manager: ProjectManager, project_dir: Path) -> None:
    assert manager.validate(project_dir) is False
    manager.create(project_dir, "Demo")
    assert manager.validate(project_dir) is True


def test_lifecycle_events_published(project_dir: Path) -> None:
    bus = EventBus()
    seen: list[str] = []
    bus.subscribe("*", lambda e: seen.append(e.event_type))
    manager = ProjectManager(FileProjectRepository(), bus)

    manager.create(project_dir, "Demo")
    manager.save()
    manager.rename("New")
    manager.close()

    assert seen == [
        EventType.PROJECT_CREATED,
        EventType.PROJECT_SAVED,
        EventType.PROJECT_RENAMED,
        EventType.PROJECT_CLOSED,
    ]


# -- DEF-01 remediation: project-scoped configuration -------------------------


def test_create_writes_default_project_config(manager: ProjectManager, project_dir: Path) -> None:
    manager.create(project_dir, "Demo")

    config_file = project_dir / "config" / "project_config.yaml"
    assert config_file.is_file()


def test_project_config_roundtrip_through_manager(
    manager: ProjectManager, project_dir: Path
) -> None:
    manager.create(project_dir, "Demo")

    config = manager.load_config()
    config.default_target_id = "stm32f407-discovery-sample"
    config.notes = "project notes"
    manager.save_config(config)

    manager.close()
    manager.open(project_dir)

    reloaded = manager.load_config()
    assert reloaded.default_target_id == "stm32f407-discovery-sample"
    assert reloaded.notes == "project notes"


def test_load_config_without_project_raises(manager: ProjectManager) -> None:
    with pytest.raises(ProjectError, match="No project is currently open"):
        manager.load_config()


def test_save_config_without_project_raises(manager: ProjectManager) -> None:
    from tinyml.infrastructure.config.schema import ProjectConfig

    with pytest.raises(ProjectError, match="No project is currently open"):
        manager.save_config(ProjectConfig())
