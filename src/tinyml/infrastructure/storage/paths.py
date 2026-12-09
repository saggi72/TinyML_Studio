"""Application data paths.

User data lives outside the source tree, under the platform's standard application data
directory. No hardcoded absolute paths.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

APP_DIR_NAME = "TinyMLStudio"


def default_user_data_dir() -> Path:
    """Return the per-user application data directory for the current platform."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if base:
            return Path(base) / APP_DIR_NAME
        return Path.home() / "AppData" / "Roaming" / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    base = os.environ.get("XDG_DATA_HOME")
    if base:
        return Path(base) / APP_DIR_NAME
    return Path.home() / ".local" / "share" / APP_DIR_NAME


@dataclass(frozen=True)
class AppPaths:
    """Resolved application directories."""

    data_dir: Path
    config_dir: Path
    log_dir: Path
    database_path: Path
    projects_dir: Path
    artifacts_dir: Path
    plugins_dir: Path

    @classmethod
    def resolve(cls, data_dir: Path | None = None) -> AppPaths:
        root = data_dir or default_user_data_dir()
        return cls(
            data_dir=root,
            config_dir=root / "config",
            log_dir=root / "logs",
            database_path=root / "tinyml_studio.db",
            projects_dir=root / "projects",
            artifacts_dir=root / "artifacts",
            plugins_dir=root / "plugins",
        )

    def ensure_directories(self) -> None:
        for directory in (
            self.data_dir,
            self.config_dir,
            self.log_dir,
            self.projects_dir,
            self.artifacts_dir,
            self.plugins_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
