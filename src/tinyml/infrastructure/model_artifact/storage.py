"""Model artifact storage: versioned files under the project artifacts directory.

Reuses the existing checksum and atomic-write utilities. Follows the same path-traversal
and no-silent-overwrite rules as ``DatasetStorage``.

Layout::

    <project>/artifacts/models/<model_id>/versions/v0001/
        manifest.json
        metadata.json
        model.bin
        preprocessing.json
        postprocessing.json
        operators.json
        quantization.json
        validation/validation_report.json
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tinyml.core.exceptions import ModelArtifactError
from tinyml.infrastructure.storage.atomic_file import atomic_write_json
from tinyml.infrastructure.storage.dataset_storage import compute_checksum

MODELS_DIR = "models"
VERSIONS_DIR = "versions"
STAGING_DIR = ".staging"
VALIDATION_DIR = "validation"

MANIFEST_FILE = "manifest.json"
METADATA_FILE = "metadata.json"
MODEL_FILE = "model.bin"
PREPROCESSING_FILE = "preprocessing.json"
POSTPROCESSING_FILE = "postprocessing.json"
OPERATORS_FILE = "operators.json"
QUANTIZATION_FILE = "quantization.json"
VALIDATION_REPORT_FILE = "validation_report.json"


@dataclass(frozen=True)
class StoredModelArtifact:
    """A model file stored in a version directory."""

    relative_path: str
    size_bytes: int
    checksum: str


class ModelArtifactStorage:
    """Filesystem storage for model artifacts, scoped to one project."""

    def __init__(self, project_path: Path) -> None:
        self._project_path = project_path.resolve()
        self._root = (self._project_path / "artifacts" / MODELS_DIR).resolve()

    @property
    def root(self) -> Path:
        return self._root

    # -- path safety ------------------------------------------------------

    def _safe(self, *parts: str) -> Path:
        for part in parts:
            if not isinstance(part, str) or not part.strip():
                raise ModelArtifactError(
                    "Storage path component must be a non-empty string",
                    code="MODEL_STORAGE_INVALID_PATH",
                )
            normalized = part.replace("\\", "/")
            if normalized.startswith("/") or ".." in normalized.split("/"):
                raise ModelArtifactError(
                    f"Path component escapes the storage root: {part!r}",
                    code="MODEL_STORAGE_PATH_TRAVERSAL",
                    context={"component": part},
                )
        candidate = self._root.joinpath(*parts).resolve()
        if candidate != self._root and self._root not in candidate.parents:
            raise ModelArtifactError(
                f"Resolved path escapes the storage root: {candidate}",
                code="MODEL_STORAGE_PATH_TRAVERSAL",
            )
        return candidate

    def model_dir(self, model_id: str) -> Path:
        return self._safe(model_id)

    def version_dir(self, model_id: str, version: int) -> Path:
        if not isinstance(version, int) or version < 1:
            raise ModelArtifactError(
                "Version must be an integer >= 1",
                code="MODEL_STORAGE_INVALID_PATH",
                context={"version": version},
            )
        return self._safe(model_id, VERSIONS_DIR, f"v{version:04d}")

    # -- creation ---------------------------------------------------------

    def create_model_dir(self, model_id: str) -> Path:
        directory = self.model_dir(model_id)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / VERSIONS_DIR).mkdir(exist_ok=True)
        return directory

    def create_version_dir(self, model_id: str, version: int) -> Path:
        directory = self.version_dir(model_id, version)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / VALIDATION_DIR).mkdir(exist_ok=True)
        return directory

    # -- artifacts --------------------------------------------------------

    def store_model_file(
        self,
        model_id: str,
        version: int,
        source_file: Path,
        *,
        overwrite: bool = False,
    ) -> StoredModelArtifact:
        """Copy a model file into a version directory."""
        if not source_file.is_file():
            raise ModelArtifactError(
                f"Source file not found: {source_file}",
                code="MODEL_STORAGE_FILE_NOT_FOUND",
            )
        target = self._safe(model_id, VERSIONS_DIR, f"v{version:04d}", MODEL_FILE)
        if target.exists() and not overwrite:
            raise ModelArtifactError(
                f"Model file already exists for {model_id} v{version}",
                code="MODEL_STORAGE_EXISTS",
                context={"path": str(target)},
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(source_file, target)
        except OSError as exc:
            raise ModelArtifactError(
                f"Failed to store model file: {source_file.name}",
                code="MODEL_STORAGE_WRITE_ERROR",
                context={"error": str(exc)},
            ) from exc
        return StoredModelArtifact(
            relative_path=MODEL_FILE,
            size_bytes=target.stat().st_size,
            checksum=compute_checksum(target),
        )

    def write_json(self, model_id: str, version: int, name: str, data: Any) -> Path:
        """Atomically write a JSON sidecar file inside a version directory."""
        if name not in (
            MANIFEST_FILE,
            METADATA_FILE,
            PREPROCESSING_FILE,
            POSTPROCESSING_FILE,
            OPERATORS_FILE,
            QUANTIZATION_FILE,
        ):
            raise ModelArtifactError(
                f"Unsupported sidecar file: {name}",
                code="MODEL_STORAGE_INVALID_PATH",
            )
        path = self._safe(model_id, VERSIONS_DIR, f"v{version:04d}", name)
        atomic_write_json(path, data)
        return path

    def write_validation_report(self, model_id: str, version: int, data: Any) -> Path:
        path = self._safe(
            model_id, VERSIONS_DIR, f"v{version:04d}", VALIDATION_DIR, VALIDATION_REPORT_FILE
        )
        atomic_write_json(path, data)
        return path

    def read_json(self, path: Path) -> dict[str, Any]:
        import json

        resolved = path.resolve()
        if resolved != self._root and self._root not in resolved.parents:
            raise ModelArtifactError(
                f"Refusing to read outside the storage root: {path}",
                code="MODEL_STORAGE_PATH_TRAVERSAL",
            )
        try:
            data = json.loads(resolved.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ModelArtifactError(
                f"Cannot read storage file: {path}",
                code="MODEL_STORAGE_READ_ERROR",
                context={"error": str(exc)},
            ) from exc
        if not isinstance(data, dict):
            raise ModelArtifactError(
                "Storage JSON root must be a mapping",
                code="MODEL_STORAGE_READ_ERROR",
            )
        return data

    # -- integrity --------------------------------------------------------

    def verify_model_file(self, model_id: str, version: int, expected_checksum: str) -> bool:
        """Return ``True`` when the stored model file matches ``expected_checksum``."""
        path = self._safe(model_id, VERSIONS_DIR, f"v{version:04d}", MODEL_FILE)
        if not path.is_file():
            raise ModelArtifactError(
                f"Model file not found for {model_id} v{version}",
                code="MODEL_STORAGE_FILE_NOT_FOUND",
            )
        return compute_checksum(path) == expected_checksum

    def model_file_path(self, model_id: str, version: int) -> Path:
        return self._safe(model_id, VERSIONS_DIR, f"v{version:04d}", MODEL_FILE)

    # -- lifecycle --------------------------------------------------------

    def archive_model(self, model_id: str) -> Path:
        source = self.model_dir(model_id)
        if not source.is_dir():
            raise ModelArtifactError(
                f"Model storage not found: {model_id}",
                code="MODEL_STORAGE_NOT_FOUND",
            )
        archive_root = self._project_path / "artifacts" / "models_archive"
        archive_root.mkdir(parents=True, exist_ok=True)
        target = archive_root / model_id
        if target.exists():
            raise ModelArtifactError(
                f"Archive target already exists: {target}",
                code="MODEL_STORAGE_EXISTS",
            )
        try:
            shutil.move(str(source), str(target))
        except OSError as exc:
            raise ModelArtifactError(
                f"Failed to archive model storage: {model_id}",
                code="MODEL_STORAGE_WRITE_ERROR",
                context={"error": str(exc)},
            ) from exc
        return target

    def delete_model(self, model_id: str) -> None:
        directory = self.model_dir(model_id)
        if not directory.exists():
            return
        try:
            shutil.rmtree(directory)
        except OSError as exc:
            raise ModelArtifactError(
                f"Failed to delete model storage: {model_id}",
                code="MODEL_STORAGE_WRITE_ERROR",
                context={"error": str(exc)},
            ) from exc

    def list_versions(self, model_id: str) -> list[int]:
        versions_dir = self._safe(model_id, VERSIONS_DIR)
        if not versions_dir.is_dir():
            return []
        versions: list[int] = []
        for path in sorted(versions_dir.iterdir()):
            if path.is_dir() and path.name.startswith("v") and path.name[1:].isdigit():
                versions.append(int(path.name[1:]))
        return versions
