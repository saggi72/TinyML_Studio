"""Integration tests for the dataset storage manager (M03)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from tinyml.core.exceptions import DatasetError
from tinyml.infrastructure.storage.dataset_storage import (
    CACHE_DIR,
    DATASET_METADATA_FILE,
    METADATA_FILE,
    SCHEMA_FILE,
    DatasetStorage,
    compute_checksum,
    compute_checksum_bytes,
)


@pytest.fixture()
def storage(tmp_path: Path) -> DatasetStorage:
    project = tmp_path / "project"
    project.mkdir()
    return DatasetStorage(project)


@pytest.fixture()
def source_file(tmp_path: Path) -> Path:
    path = tmp_path / "input.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8")
    return path


# -- directories --------------------------------------------------------------


def test_create_root(storage: DatasetStorage) -> None:
    root = storage.create_root()

    assert root.is_dir()
    assert root == storage.root


def test_create_dataset_dir(storage: DatasetStorage) -> None:
    directory = storage.create_dataset_dir("ds1", metadata={"name": "Demo"})

    assert (directory / DATASET_METADATA_FILE).is_file()
    assert (directory / "versions").is_dir()
    assert (directory / "previews").is_dir()
    assert (directory / CACHE_DIR).is_dir()


def test_create_version_dir(storage: DatasetStorage) -> None:
    directory = storage.create_version_dir(
        "ds1", 1, metadata={"m": 1}, schema={"columns": []}
    )

    assert directory.name == "v0001"
    assert (directory / METADATA_FILE).is_file()
    assert (directory / SCHEMA_FILE).is_file()
    assert (directory / "source").is_dir()
    assert (directory / "data").is_dir()


def test_version_dir_zero_padded(storage: DatasetStorage) -> None:
    assert storage.version_dir("ds1", 7).name == "v0007"
    assert storage.version_dir("ds1", 1234).name == "v1234"


def test_version_dir_rejects_invalid_number(storage: DatasetStorage) -> None:
    with pytest.raises(DatasetError, match="Version number"):
        storage.version_dir("ds1", 0)


# -- artifacts ----------------------------------------------------------------


def test_store_artifact(storage: DatasetStorage, source_file: Path) -> None:
    storage.create_version_dir("ds1", 1)

    artifact = storage.store_artifact("ds1", 1, source_file)

    assert artifact.relative_path == "source/input.csv"
    assert artifact.size_bytes == source_file.stat().st_size
    assert artifact.checksum == compute_checksum(source_file)


def test_store_artifact_prevents_overwrite(storage: DatasetStorage, source_file: Path) -> None:
    storage.create_version_dir("ds1", 1)
    storage.store_artifact("ds1", 1, source_file)

    with pytest.raises(DatasetError, match="already exists"):
        storage.store_artifact("ds1", 1, source_file)


def test_store_artifact_allows_explicit_overwrite(
    storage: DatasetStorage, source_file: Path
) -> None:
    storage.create_version_dir("ds1", 1)
    storage.store_artifact("ds1", 1, source_file)

    artifact = storage.store_artifact("ds1", 1, source_file, overwrite=True)

    assert artifact.relative_path == "source/input.csv"


def test_store_artifact_missing_source(storage: DatasetStorage, tmp_path: Path) -> None:
    storage.create_version_dir("ds1", 1)

    with pytest.raises(DatasetError, match="Source file not found"):
        storage.store_artifact("ds1", 1, tmp_path / "missing.csv")


def test_store_artifact_invalid_area(storage: DatasetStorage, source_file: Path) -> None:
    storage.create_version_dir("ds1", 1)

    with pytest.raises(DatasetError, match="Invalid artifact area"):
        storage.store_artifact("ds1", 1, source_file, area="../../escape")


def test_list_artifacts(storage: DatasetStorage, source_file: Path) -> None:
    storage.create_version_dir("ds1", 1, metadata={}, schema={})
    storage.store_artifact("ds1", 1, source_file)

    artifacts = storage.list_artifacts("ds1", 1)

    assert [a.relative_path for a in artifacts] == ["source/input.csv"]


def test_list_artifacts_missing_version(storage: DatasetStorage) -> None:
    assert storage.list_artifacts("ds1", 9) == []


def test_verify_artifact(storage: DatasetStorage, source_file: Path) -> None:
    storage.create_version_dir("ds1", 1)
    artifact = storage.store_artifact("ds1", 1, source_file)

    assert storage.verify_artifact("ds1", 1, artifact.relative_path, artifact.checksum) is True


def test_verify_artifact_detects_tampering(storage: DatasetStorage, source_file: Path) -> None:
    storage.create_version_dir("ds1", 1)
    artifact = storage.store_artifact("ds1", 1, source_file)
    # Corrupt the stored copy.
    stored = storage.version_dir("ds1", 1) / artifact.relative_path
    stored.write_text("tampered", encoding="utf-8")

    assert storage.verify_artifact("ds1", 1, artifact.relative_path, artifact.checksum) is False


def test_verify_artifact_missing_file(storage: DatasetStorage) -> None:
    storage.create_version_dir("ds1", 1)

    with pytest.raises(DatasetError, match="Artifact not found"):
        storage.verify_artifact("ds1", 1, "source/missing.csv", "abc")


# -- checksums ----------------------------------------------------------------


def test_checksum_is_deterministic(source_file: Path) -> None:
    assert compute_checksum(source_file) == compute_checksum(source_file)


def test_checksum_bytes_matches_file(source_file: Path) -> None:
    assert compute_checksum_bytes(source_file.read_bytes()) == compute_checksum(source_file)


def test_checksum_missing_file(tmp_path: Path) -> None:
    with pytest.raises(DatasetError, match="Cannot read file"):
        compute_checksum(tmp_path / "missing.bin")


# -- security -----------------------------------------------------------------


def test_rejects_path_traversal_dataset_id(storage: DatasetStorage) -> None:
    with pytest.raises(DatasetError, match="escapes"):
        storage.dataset_dir("../escape")


def test_rejects_absolute_path_component(storage: DatasetStorage) -> None:
    with pytest.raises(DatasetError, match="escapes"):
        storage.dataset_dir("/etc")


def test_rejects_nested_traversal(storage: DatasetStorage) -> None:
    with pytest.raises(DatasetError, match="escapes"):
        storage.version_dir("ds1/../../..", 1)


def test_read_json_outside_root_rejected(storage: DatasetStorage, tmp_path: Path) -> None:
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")

    with pytest.raises(DatasetError, match="outside the storage root"):
        storage.read_json(outside)


def test_read_json_inside_root(storage: DatasetStorage) -> None:
    storage.create_version_dir("ds1", 1, metadata={"k": "v"})
    path = storage.version_dir("ds1", 1) / METADATA_FILE

    assert storage.read_json(path) == {"k": "v"}


# -- lifecycle ----------------------------------------------------------------


def test_archive_storage(storage: DatasetStorage, source_file: Path) -> None:
    storage.create_version_dir("ds1", 1)
    storage.store_artifact("ds1", 1, source_file)

    target = storage.archive_storage("ds1")

    assert target.is_dir()
    assert not storage.dataset_dir("ds1").exists()
    assert (target / "versions" / "v0001" / "source" / "input.csv").is_file()


def test_archive_missing_storage(storage: DatasetStorage) -> None:
    with pytest.raises(DatasetError, match="not found"):
        storage.archive_storage("missing")


def test_archive_target_exists(storage: DatasetStorage) -> None:
    storage.create_dataset_dir("ds1")
    (storage.root.parent / "artifacts" / "datasets" / "ds1").mkdir(parents=True)

    with pytest.raises(DatasetError, match="already exists"):
        storage.archive_storage("ds1")


def test_delete_storage(storage: DatasetStorage) -> None:
    storage.create_dataset_dir("ds1")

    storage.delete_storage("ds1")

    assert not storage.dataset_dir("ds1").exists()


def test_delete_missing_storage_is_noop(storage: DatasetStorage) -> None:
    storage.delete_storage("missing")


def test_cleanup_cache(storage: DatasetStorage) -> None:
    directory = storage.create_dataset_dir("ds1")
    (directory / CACHE_DIR / "tmp1.bin").write_bytes(b"x")
    (directory / CACHE_DIR / "sub").mkdir()
    (directory / CACHE_DIR / "sub" / "tmp2.bin").write_bytes(b"y")

    removed = storage.cleanup_cache("ds1")

    assert removed == 2
    assert list((directory / CACHE_DIR).iterdir()) == []


def test_cleanup_missing_cache(storage: DatasetStorage) -> None:
    assert storage.cleanup_cache("missing") == 0


# -- atomic behavior ----------------------------------------------------------


def test_metadata_write_is_atomic(storage: DatasetStorage) -> None:
    storage.create_version_dir("ds1", 1)

    storage.write_metadata("ds1", 1, {"step": 1})
    storage.write_metadata("ds1", 1, {"step": 2})

    path = storage.version_dir("ds1", 1) / METADATA_FILE
    assert storage.read_json(path) == {"step": 2}
    # No temporary files left behind.
    assert not list(path.parent.glob(".*.tmp"))


def test_write_schema(storage: DatasetStorage) -> None:
    storage.create_version_dir("ds1", 1)

    storage.write_schema("ds1", 1, {"columns": [{"name": "x"}]})

    path = storage.version_dir("ds1", 1) / SCHEMA_FILE
    assert storage.read_json(path)["columns"][0]["name"] == "x"


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission semantics")
def test_permission_error_is_wrapped(storage: DatasetStorage, source_file: Path) -> None:
    storage.create_version_dir("ds1", 1)
    target_dir = storage.version_dir("ds1", 1) / "source"
    target_dir.mkdir(exist_ok=True)
    target_dir.chmod(0o500)
    try:
        with pytest.raises(DatasetError, match="Failed to store artifact"):
            storage.store_artifact("ds1", 1, source_file)
    finally:
        target_dir.chmod(0o700)
