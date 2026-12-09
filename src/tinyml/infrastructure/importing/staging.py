"""Staging manager: isolated import workspaces with safe cleanup.

Staging lives under ``<project>/datasets/.staging/<import_id>/`` so it is on the same
filesystem as the final dataset storage (fast, atomic-friendly moves) and never touches
the original source files.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from tinyml.core.exceptions import ImportStorageError

STAGING_DIR = ".staging"


class StagingManager:
    """Creates, inspects and cleans import staging workspaces for one project."""

    def __init__(self, project_path: Path) -> None:
        self._project_path = project_path.resolve()
        self._root = (self._project_path / "datasets" / STAGING_DIR).resolve()

    @property
    def root(self) -> Path:
        return self._root

    def _safe(self, import_id: str) -> Path:
        if not isinstance(import_id, str) or not import_id.strip():
            raise ImportStorageError(
                "Staging requires a non-empty import id",
                code="IMPORT_STORAGE_INVALID_PATH",
            )
        normalized = import_id.replace("\\", "/")
        if normalized.startswith("/") or ".." in normalized.split("/"):
            raise ImportStorageError(
                f"Import id escapes the staging root: {import_id!r}",
                code="IMPORT_STORAGE_PATH_TRAVERSAL",
                context={"import_id": import_id},
            )
        candidate = (self._root / import_id).resolve()
        if candidate != self._root and self._root not in candidate.parents:
            raise ImportStorageError(
                f"Resolved staging path escapes the root: {candidate}",
                code="IMPORT_STORAGE_PATH_TRAVERSAL",
            )
        return candidate

    def workspace(self, import_id: str) -> Path:
        return self._safe(import_id)

    def create_workspace(self, import_id: str) -> Path:
        workspace = self._safe(import_id)
        try:
            workspace.mkdir(parents=True, exist_ok=True)
            (workspace / "artifacts").mkdir(exist_ok=True)
        except OSError as exc:
            raise ImportStorageError(
                f"Failed to create staging workspace: {import_id}",
                code="IMPORT_STORAGE_WRITE_ERROR",
                context={"error": str(exc)},
            ) from exc
        return workspace

    def artifacts_dir(self, import_id: str) -> Path:
        return self._safe(import_id) / "artifacts"

    def cleanup(self, import_id: str) -> None:
        """Remove a staging workspace. Missing workspaces are ignored."""
        workspace = self._safe(import_id)
        if not workspace.exists():
            return
        try:
            shutil.rmtree(workspace)
        except OSError as exc:
            raise ImportStorageError(
                f"Failed to clean staging workspace: {import_id}",
                code="IMPORT_STORAGE_WRITE_ERROR",
                context={"error": str(exc)},
            ) from exc

    def list_workspaces(self) -> list[str]:
        """Return import ids with leftover staging workspaces (recovery inspection)."""
        if not self._root.is_dir():
            return []
        return sorted(p.name for p in self._root.iterdir() if p.is_dir())
