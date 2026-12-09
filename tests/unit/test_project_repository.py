"""Unit tests for project domain and repository."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tinyml.core.exceptions import ProjectError
from tinyml.domain.project.project import PROJECT_METADATA_FILE, Project
from tinyml.infrastructure.repositories.project_repository import FileProjectRepository


@pytest.fixture()
def repository() -> FileProjectRepository:
    return FileProjectRepository()


def test_create_project_creates_structure(
    repository: FileProjectRepository, project_dir: Path
) -> None:
    project = Project.create(project_dir, "Demo")

    repository.create(project)

    assert (project_dir / PROJECT_METADATA_FILE).is_file()
    for sub in ("config", "datasets", "workflows", "models", "experiments", "deployments"):
        assert (project_dir / sub).is_dir()


def test_create_rejects_existing_non_empty_directory(
    repository: FileProjectRepository, project_dir: Path
) -> None:
    project_dir.mkdir(parents=True)
    (project_dir / "existing.txt").write_text("data")
    project = Project.create(project_dir, "Demo")

    with pytest.raises(ProjectError, match="already exists"):
        repository.create(project)


def test_save_and_load_roundtrip(repository: FileProjectRepository, project_dir: Path) -> None:
    project = Project.create(project_dir, "Demo", description="desc")
    repository.create(project)
    project.metadata.description = "updated"
    repository.save(project)

    loaded = repository.load(project_dir)

    assert loaded.project_id == project.project_id
    assert loaded.project_name == "Demo"
    assert loaded.metadata.description == "updated"


def test_load_missing_project_raises(repository: FileProjectRepository, project_dir: Path) -> None:
    with pytest.raises(ProjectError, match="Not a TinyML Studio project"):
        repository.load(project_dir)


def test_load_corrupted_json_raises(repository: FileProjectRepository, project_dir: Path) -> None:
    project_dir.mkdir(parents=True)
    (project_dir / PROJECT_METADATA_FILE).write_text("{not valid json")

    with pytest.raises(ProjectError, match="Corrupted"):
        repository.load(project_dir)


def test_load_missing_required_fields_raises(
    repository: FileProjectRepository, project_dir: Path
) -> None:
    project_dir.mkdir(parents=True)
    (project_dir / PROJECT_METADATA_FILE).write_text(json.dumps({"project_id": "x"}))

    with pytest.raises(ProjectError, match="missing required fields"):
        repository.load(project_dir)


def test_load_unsupported_schema_version_raises(
    repository: FileProjectRepository, project_dir: Path
) -> None:
    project_dir.mkdir(parents=True)
    (project_dir / PROJECT_METADATA_FILE).write_text(
        json.dumps(
            {
                "project_id": "x",
                "project_name": "Demo",
                "created_at": "2026-01-01T00:00:00+00:00",
                "updated_at": "2026-01-01T00:00:00+00:00",
                "schema_version": 999,
            }
        )
    )

    with pytest.raises(ProjectError, match="Unsupported project schema version"):
        repository.load(project_dir)


def test_exists(repository: FileProjectRepository, project_dir: Path) -> None:
    assert repository.exists(project_dir) is False
    repository.create(Project.create(project_dir, "Demo"))
    assert repository.exists(project_dir) is True
