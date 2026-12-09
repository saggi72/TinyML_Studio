"""Integration tests for model artifact storage (ADP-M02)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.core.exceptions import ModelArtifactError
from tinyml.infrastructure.model_artifact.storage import (
    MANIFEST_FILE,
    MODEL_FILE,
    ModelArtifactStorage,
)
from tinyml.infrastructure.storage.dataset_storage import compute_checksum


@pytest.fixture()
def storage(tmp_path: Path) -> ModelArtifactStorage:
    project = tmp_path / "project"
    project.mkdir()
    return ModelArtifactStorage(project)


@pytest.fixture()
def model_file(tmp_path: Path) -> Path:
    path = tmp_path / "model.onnx"
    path.write_bytes(b"fake-onnx-bytes")
    return path


def test_create_model_and_version_dir(storage: ModelArtifactStorage) -> None:
    storage.create_model_dir("m1")
    directory = storage.create_version_dir("m1", 1)

    assert directory.name == "v0001"
    assert (directory / "validation").is_dir()


def test_version_dir_zero_padded(storage: ModelArtifactStorage) -> None:
    assert storage.version_dir("m1", 7).name == "v0007"


def test_store_model_file(storage: ModelArtifactStorage, model_file: Path) -> None:
    storage.create_version_dir("m1", 1)

    stored = storage.store_model_file("m1", 1, model_file)

    assert stored.relative_path == MODEL_FILE
    assert stored.checksum == compute_checksum(model_file)


def test_store_prevents_overwrite(storage: ModelArtifactStorage, model_file: Path) -> None:
    storage.create_version_dir("m1", 1)
    storage.store_model_file("m1", 1, model_file)

    with pytest.raises(ModelArtifactError, match="already exists"):
        storage.store_model_file("m1", 1, model_file)


def test_store_missing_source(storage: ModelArtifactStorage, tmp_path: Path) -> None:
    storage.create_version_dir("m1", 1)

    with pytest.raises(ModelArtifactError, match="Source file not found"):
        storage.store_model_file("m1", 1, tmp_path / "missing.onnx")


def test_verify_model_file(storage: ModelArtifactStorage, model_file: Path) -> None:
    storage.create_version_dir("m1", 1)
    stored = storage.store_model_file("m1", 1, model_file)

    assert storage.verify_model_file("m1", 1, stored.checksum) is True


def test_verify_detects_tampering(storage: ModelArtifactStorage, model_file: Path) -> None:
    storage.create_version_dir("m1", 1)
    stored = storage.store_model_file("m1", 1, model_file)
    storage.model_file_path("m1", 1).write_bytes(b"tampered")

    assert storage.verify_model_file("m1", 1, stored.checksum) is False


def test_verify_missing_file(storage: ModelArtifactStorage) -> None:
    storage.create_version_dir("m1", 1)

    with pytest.raises(ModelArtifactError, match="Model file not found"):
        storage.verify_model_file("m1", 1, "abc")


def test_write_and_read_json(storage: ModelArtifactStorage) -> None:
    storage.create_version_dir("m1", 1)

    path = storage.write_json("m1", 1, MANIFEST_FILE, {"k": "v"})

    assert storage.read_json(path) == {"k": "v"}


def test_write_json_rejects_unknown_sidecar(storage: ModelArtifactStorage) -> None:
    storage.create_version_dir("m1", 1)

    with pytest.raises(ModelArtifactError, match="Unsupported sidecar"):
        storage.write_json("m1", 1, "evil.json", {})


def test_validation_report(storage: ModelArtifactStorage) -> None:
    storage.create_version_dir("m1", 1)

    path = storage.write_validation_report("m1", 1, {"status": "PASSED"})

    assert storage.read_json(path)["status"] == "PASSED"


def test_path_traversal_rejected(storage: ModelArtifactStorage) -> None:
    with pytest.raises(ModelArtifactError, match="escapes"):
        storage.model_dir("../escape")
    with pytest.raises(ModelArtifactError, match="escapes"):
        storage.model_dir("/etc")


def test_read_json_outside_root_rejected(storage: ModelArtifactStorage, tmp_path: Path) -> None:
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")

    with pytest.raises(ModelArtifactError, match="outside the storage root"):
        storage.read_json(outside)


def test_archive_model(storage: ModelArtifactStorage, model_file: Path) -> None:
    storage.create_version_dir("m1", 1)
    storage.store_model_file("m1", 1, model_file)

    target = storage.archive_model("m1")

    assert target.is_dir()
    assert not storage.model_dir("m1").exists()


def test_archive_missing(storage: ModelArtifactStorage) -> None:
    with pytest.raises(ModelArtifactError, match="not found"):
        storage.archive_model("missing")


def test_delete_model(storage: ModelArtifactStorage) -> None:
    storage.create_model_dir("m1")

    storage.delete_model("m1")

    assert not storage.model_dir("m1").exists()


def test_list_versions(storage: ModelArtifactStorage) -> None:
    storage.create_version_dir("m1", 1)
    storage.create_version_dir("m1", 3)

    assert storage.list_versions("m1") == [1, 3]


def test_list_versions_missing_model(storage: ModelArtifactStorage) -> None:
    assert storage.list_versions("missing") == []
