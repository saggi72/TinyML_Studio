"""Integration tests for the SQLite dataset repository (M02)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.core.exceptions import DatasetError
from tinyml.domain.dataset import (
    Dataset,
    DatasetFileReference,
    DatasetLifecycle,
    DatasetSchema,
    DatasetStatistics,
    DatasetType,
    DatasetVersion,
)
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.repositories.dataset_repository import SqliteDatasetRepository


@pytest.fixture()
def repository(tmp_path: Path):
    database = Database(tmp_path / "datasets.db")
    database.initialize()
    yield SqliteDatasetRepository(database)
    database.dispose()


def _dataset(project_id: str = "project-1", name: str = "Demo") -> Dataset:
    return Dataset.create(project_id, name, dataset_type=DatasetType.TABULAR)


def test_create_and_get_dataset(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()

    repository.create_dataset(dataset)
    loaded = repository.get_dataset(dataset.dataset_id)

    assert loaded == dataset


def test_duplicate_dataset_id_rejected(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)

    with pytest.raises(DatasetError, match="already exists"):
        repository.create_dataset(dataset)


def test_get_missing_dataset_raises(repository: SqliteDatasetRepository) -> None:
    with pytest.raises(DatasetError, match="not found"):
        repository.get_dataset("missing")


def test_update_dataset(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)
    dataset.name = "Renamed"
    dataset.description = "updated"

    repository.update_dataset(dataset)
    loaded = repository.get_dataset(dataset.dataset_id)

    assert loaded.name == "Renamed"
    assert loaded.description == "updated"


def test_list_datasets_deterministic_order(repository: SqliteDatasetRepository) -> None:
    """Ordering contract: created_at, then dataset_id (stable across repeated queries)."""
    from datetime import UTC, datetime, timedelta

    base = datetime(2026, 1, 1, tzinfo=UTC)
    first = _dataset(name="A")
    first.created_at = base
    second = _dataset(name="B")
    second.created_at = base + timedelta(seconds=1)
    repository.create_dataset(second)
    repository.create_dataset(first)

    listed = repository.list_datasets("project-1")
    listed_again = repository.list_datasets("project-1")

    assert [d.dataset_id for d in listed] == [first.dataset_id, second.dataset_id]
    assert [d.dataset_id for d in listed] == [d.dataset_id for d in listed_again]


def test_project_isolation(repository: SqliteDatasetRepository) -> None:
    repository.create_dataset(_dataset("project-1", "A"))
    repository.create_dataset(_dataset("project-2", "B"))

    assert len(repository.list_datasets("project-1")) == 1
    assert len(repository.list_datasets("project-2")) == 1


def test_list_by_lifecycle(repository: SqliteDatasetRepository) -> None:
    active = _dataset(name="A")
    archived = _dataset(name="B")
    repository.create_dataset(active)
    repository.create_dataset(archived)
    repository.archive_dataset(archived.dataset_id)

    assert [d.dataset_id for d in repository.list_datasets(
        "project-1", lifecycle=DatasetLifecycle.ARCHIVED
    )] == [archived.dataset_id]


def test_archive_dataset(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)

    archived = repository.archive_dataset(dataset.dataset_id)

    assert archived.lifecycle == DatasetLifecycle.ARCHIVED
    assert repository.get_dataset(dataset.dataset_id).lifecycle == DatasetLifecycle.ARCHIVED


def test_delete_dataset_removes_versions(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)
    repository.create_version(DatasetVersion.create(dataset.dataset_id, 1, "c1"))

    repository.delete_dataset(dataset.dataset_id)

    with pytest.raises(DatasetError, match="not found"):
        repository.get_dataset(dataset.dataset_id)
    assert repository.list_versions(dataset.dataset_id) == []


def test_create_multiple_versions(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)
    v1 = DatasetVersion.create(dataset.dataset_id, 1, "c1")
    v2 = DatasetVersion.create(dataset.dataset_id, 2, "c2", parent_version_number=1)

    repository.create_version(v1)
    repository.create_version(v2)

    assert [v.version_number for v in repository.list_versions(dataset.dataset_id)] == [1, 2]


def test_duplicate_version_number_rejected(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)
    repository.create_version(DatasetVersion.create(dataset.dataset_id, 1, "c1"))

    with pytest.raises(DatasetError, match="already exists"):
        repository.create_version(DatasetVersion.create(dataset.dataset_id, 1, "c2"))


def test_version_requires_existing_dataset(repository: SqliteDatasetRepository) -> None:
    with pytest.raises(DatasetError, match="Dataset not found"):
        repository.create_version(DatasetVersion.create("missing", 1, "c"))


def test_get_missing_version_raises(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)

    with pytest.raises(DatasetError, match="Version 5 not found"):
        repository.get_version(dataset.dataset_id, 5)


def test_set_current_version(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)
    repository.create_version(DatasetVersion.create(dataset.dataset_id, 1, "c1"))
    repository.create_version(DatasetVersion.create(dataset.dataset_id, 2, "c2"))

    updated = repository.set_current_version(dataset.dataset_id, 2)

    assert updated.current_version == 2
    assert repository.get_dataset(dataset.dataset_id).current_version == 2


def test_set_current_version_missing_version_raises(
    repository: SqliteDatasetRepository,
) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)

    with pytest.raises(DatasetError, match="not found"):
        repository.set_current_version(dataset.dataset_id, 9)


def test_version_payload_roundtrip(repository: SqliteDatasetRepository) -> None:
    dataset = _dataset()
    repository.create_dataset(dataset)
    version = DatasetVersion.create(
        dataset.dataset_id,
        1,
        "checksum",
        schema_snapshot=DatasetSchema(),
        file_references=(DatasetFileReference("f", "source/a.csv"),),
        statistics=DatasetStatistics(row_count=3),
    )
    repository.create_version(version)

    loaded = repository.get_version(dataset.dataset_id, 1)

    assert loaded == version


def test_transaction_rollback_on_duplicate_version(
    repository: SqliteDatasetRepository,
) -> None:
    """A failed version insert must not leave a partial row behind."""
    dataset = _dataset()
    repository.create_dataset(dataset)
    repository.create_version(DatasetVersion.create(dataset.dataset_id, 1, "c1"))

    with pytest.raises(DatasetError):
        repository.create_version(DatasetVersion.create(dataset.dataset_id, 1, "c2"))

    versions = repository.list_versions(dataset.dataset_id)
    assert len(versions) == 1
    assert versions[0].content_checksum == "c1"
