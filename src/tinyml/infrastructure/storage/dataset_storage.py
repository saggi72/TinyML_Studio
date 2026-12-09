"""Dataset storage manager: filesystem artifacts for datasets.

Responsibilities are strictly filesystem-only. Dataset metadata lives in the database
(``DatasetRepository``); this class never touches SQL.

Layout (inside a project directory)::

    datasets/<dataset_id>/
        dataset.json
        versions/v0001/{metadata.json, schema.json, source/, data/}
        previews/
        cache/

Security rules:

- Every resolved path must stay inside the project datasets root (path traversal is
  rejected, including symlink escapes).
- Existing files are never overwritten unless explicitly requested.
- Writes are atomic where practical.
- Stored files are never executed; no pickle is used.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tinyml.core.exceptions import DatasetError
from tinyml.infrastructure.storage.atomic_file import atomic_write_json, atomic_write_text

DATASETS_DIR = "datasets"
DATASET_METADATA_FILE = "dataset.json"
VERSIONS_DIR = "versions"
PREVIEWS_DIR = "previews"
CACHE_DIR = "cache"
SOURCE_DIR = "source"
DATA_DIR = "data"
METADATA_FILE = "metadata.json"
SCHEMA_FILE = "schema.json"

CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class StoredArtifact:
    """A file stored inside a dataset version directory."""

    relative_path: str
    size_bytes: int
    checksum: str


class DatasetStorage:
    """Filesystem storage for dataset artifacts, scoped to one project."""

    def __init__(self, project_path: Path) -> None:
        self._project_path = project_path.resolve()
        self._root = (self._project_path / DATASETS_DIR).resolve()

    # -- path resolution --------------------------------------------------

    @property
    def root(self) -> Path:
        return self._root

    def _safe_path(self, *parts: str) -> Path:
        """Resolve ``parts`` under the datasets root, rejecting escapes."""
        for part in parts:
            if not isinstance(part, str) or not part.strip():
                raise DatasetError(
                    "Storage path component must be a non-empty string",
                    code="DATASET_STORAGE_INVALID_PATH",
                )
            normalized = part.replace("\\", "/")
            if normalized.startswith("/") or ".." in normalized.split("/"):
                raise DatasetError(
                    f"Path component escapes the storage root: {part!r}",
                    code="DATASET_STORAGE_PATH_TRAVERSAL",
                    context={"component": part},
                )
        candidate = self._root.joinpath(*parts).resolve()
        if candidate != self._root and self._root not in candidate.parents:
            raise DatasetError(
                f"Resolved path escapes the storage root: {candidate}",
                code="DATASET_STORAGE_PATH_TRAVERSAL",
                context={"path": str(candidate)},
            )
        return candidate

    def dataset_dir(self, dataset_id: str) -> Path:
        return self._safe_path(dataset_id)

    def version_dir(self, dataset_id: str, version_number: int) -> Path:
        if not isinstance(version_number, int) or version_number < 1:
            raise DatasetError(
                "Version number must be an integer >= 1",
                code="DATASET_STORAGE_INVALID_PATH",
                context={"version_number": version_number},
            )
        return self._safe_path(dataset_id, VERSIONS_DIR, f"v{version_number:04d}")

    # -- directory creation -----------------------------------------------

    def create_root(self) -> Path:
        self._root.mkdir(parents=True, exist_ok=True)
        return self._root

    def create_dataset_dir(
        self, dataset_id: str, *, metadata: dict[str, Any] | None = None
    ) -> Path:
        directory = self.dataset_dir(dataset_id)
        directory.mkdir(parents=True, exist_ok=True)
        for sub in (VERSIONS_DIR, PREVIEWS_DIR, CACHE_DIR):
            (directory / sub).mkdir(exist_ok=True)
        if metadata is not None:
            atomic_write_json(directory / DATASET_METADATA_FILE, metadata)
        return directory

    def create_version_dir(
        self,
        dataset_id: str,
        version_number: int,
        *,
        metadata: dict[str, Any] | None = None,
        schema: dict[str, Any] | None = None,
    ) -> Path:
        directory = self.version_dir(dataset_id, version_number)
        directory.mkdir(parents=True, exist_ok=True)
        for sub in (SOURCE_DIR, DATA_DIR):
            (directory / sub).mkdir(exist_ok=True)
        if metadata is not None:
            atomic_write_json(directory / METADATA_FILE, metadata)
        if schema is not None:
            atomic_write_json(directory / SCHEMA_FILE, schema)
        return directory

    # -- artifacts --------------------------------------------------------

    def store_artifact(
        self,
        dataset_id: str,
        version_number: int,
        source_file: Path,
        *,
        area: str = SOURCE_DIR,
        overwrite: bool = False,
    ) -> StoredArtifact:
        """Copy ``source_file`` into a version directory and return its artifact record."""
        if area not in (SOURCE_DIR, DATA_DIR):
            raise DatasetError(
                f"Invalid artifact area: {area!r}",
                code="DATASET_STORAGE_INVALID_PATH",
                context={"allowed": [SOURCE_DIR, DATA_DIR]},
            )
        if not source_file.is_file():
            raise DatasetError(
                f"Source file not found: {source_file}",
                code="DATASET_STORAGE_FILE_NOT_FOUND",
                context={"path": str(source_file)},
            )
        target = self._safe_path(
            dataset_id, VERSIONS_DIR, f"v{version_number:04d}", area, source_file.name
        )
        if target.exists() and not overwrite:
            raise DatasetError(
                f"Artifact already exists: {target.name}",
                code="DATASET_STORAGE_EXISTS",
                context={"path": str(target)},
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(source_file, target)
        except OSError as exc:
            raise DatasetError(
                f"Failed to store artifact: {source_file.name}",
                code="DATASET_STORAGE_WRITE_ERROR",
                context={"error": str(exc)},
            ) from exc
        version_root = self.version_dir(dataset_id, version_number)
        return StoredArtifact(
            relative_path=target.relative_to(version_root).as_posix(),
            size_bytes=target.stat().st_size,
            checksum=compute_checksum(target),
        )

    def list_artifacts(self, dataset_id: str, version_number: int) -> list[StoredArtifact]:
        """List stored artifacts of a version in deterministic order."""
        directory = self.version_dir(dataset_id, version_number)
        if not directory.is_dir():
            return []
        artifacts: list[StoredArtifact] = []
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.name not in (METADATA_FILE, SCHEMA_FILE):
                artifacts.append(
                    StoredArtifact(
                        relative_path=path.relative_to(directory).as_posix(),
                        size_bytes=path.stat().st_size,
                        checksum=compute_checksum(path),
                    )
                )
        return artifacts

    def verify_artifact(
        self,
        dataset_id: str,
        version_number: int,
        relative_path: str,
        expected_checksum: str,
    ) -> bool:
        """Return ``True`` when the stored file matches ``expected_checksum``."""
        path = self._safe_path(
            dataset_id, VERSIONS_DIR, f"v{version_number:04d}", *relative_path.split("/")
        )
        if not path.is_file():
            raise DatasetError(
                f"Artifact not found: {relative_path}",
                code="DATASET_STORAGE_FILE_NOT_FOUND",
                context={"path": relative_path},
            )
        return compute_checksum(path) == expected_checksum

    def write_metadata(
        self, dataset_id: str, version_number: int, metadata: dict[str, Any]
    ) -> Path:
        path = self._safe_path(dataset_id, VERSIONS_DIR, f"v{version_number:04d}", METADATA_FILE)
        atomic_write_json(path, metadata)
        return path

    def write_schema(self, dataset_id: str, version_number: int, schema: dict[str, Any]) -> Path:
        path = self._safe_path(dataset_id, VERSIONS_DIR, f"v{version_number:04d}", SCHEMA_FILE)
        atomic_write_json(path, schema)
        return path

    def read_json(self, path: Path) -> dict[str, Any]:
        """Read a JSON file that must live inside the storage root."""
        resolved = path.resolve()
        if resolved != self._root and self._root not in resolved.parents:
            raise DatasetError(
                f"Refusing to read outside the storage root: {path}",
                code="DATASET_STORAGE_PATH_TRAVERSAL",
            )
        try:
            data = json.loads(resolved.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DatasetError(
                f"Cannot read storage file: {path}",
                code="DATASET_STORAGE_READ_ERROR",
                context={"error": str(exc)},
            ) from exc
        if not isinstance(data, dict):
            raise DatasetError(
                "Storage JSON root must be a mapping",
                code="DATASET_STORAGE_READ_ERROR",
            )
        return data

    # -- lifecycle --------------------------------------------------------

    def archive_storage(self, dataset_id: str) -> Path:
        """Move a dataset directory into the project ``artifacts/`` area."""
        source = self.dataset_dir(dataset_id)
        if not source.is_dir():
            raise DatasetError(
                f"Dataset storage not found: {dataset_id}",
                code="DATASET_STORAGE_NOT_FOUND",
                context={"dataset_id": dataset_id},
            )
        archive_root = self._project_path / "artifacts" / "datasets"
        archive_root.mkdir(parents=True, exist_ok=True)
        target = archive_root / dataset_id
        if target.exists():
            raise DatasetError(
                f"Archive target already exists: {target}",
                code="DATASET_STORAGE_EXISTS",
            )
        try:
            shutil.move(str(source), str(target))
        except OSError as exc:
            raise DatasetError(
                f"Failed to archive dataset storage: {dataset_id}",
                code="DATASET_STORAGE_WRITE_ERROR",
                context={"error": str(exc)},
            ) from exc
        return target

    def delete_storage(self, dataset_id: str) -> None:
        directory = self.dataset_dir(dataset_id)
        if not directory.exists():
            return
        try:
            shutil.rmtree(directory)
        except OSError as exc:
            raise DatasetError(
                f"Failed to delete dataset storage: {dataset_id}",
                code="DATASET_STORAGE_WRITE_ERROR",
                context={"error": str(exc)},
            ) from exc

    def cleanup_cache(self, dataset_id: str) -> int:
        """Remove temporary files from the dataset cache directory. Returns file count."""
        cache = self._safe_path(dataset_id, CACHE_DIR)
        if not cache.is_dir():
            return 0
        removed = 0
        for path in cache.iterdir():
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
                removed += 1
            except OSError as exc:
                raise DatasetError(
                    f"Failed to clean cache entry: {path.name}",
                    code="DATASET_STORAGE_WRITE_ERROR",
                    context={"error": str(exc)},
                ) from exc
        return removed


def compute_checksum(path: Path, algorithm: str = "sha256") -> str:
    """Return the hex digest of a file, streamed in chunks."""
    digest = hashlib.new(algorithm)
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
                digest.update(chunk)
    except OSError as exc:
        raise DatasetError(
            f"Cannot read file for checksum: {path}",
            code="DATASET_STORAGE_READ_ERROR",
            context={"error": str(exc)},
        ) from exc
    return digest.hexdigest()


def compute_checksum_bytes(data: bytes, algorithm: str = "sha256") -> str:
    """Return the hex digest of an in-memory payload."""
    digest = hashlib.new(algorithm)
    digest.update(data)
    return digest.hexdigest()


__all__ = [
    "DatasetStorage",
    "StoredArtifact",
    "atomic_write_text",
    "compute_checksum",
    "compute_checksum_bytes",
]
