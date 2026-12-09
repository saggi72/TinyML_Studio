"""Project-scoped configuration manager.

Loads and saves :class:`ProjectConfig` from ``<project>/config/project_config.yaml``
(or ``.yml`` / ``.json``). Rules mirror the application :class:`ConfigManager`:

- Missing file yields validated defaults.
- Invalid configuration is reported with a clear error; the original file is never
  overwritten by a failed parse.
- Saves are atomic.
- Unsupported schema versions are rejected.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from tinyml.core.exceptions import ConfigurationError
from tinyml.infrastructure.config.schema import PROJECT_CONFIG_SCHEMA_VERSION, ProjectConfig
from tinyml.infrastructure.storage.atomic_file import atomic_write_text

PROJECT_CONFIG_DIR = "config"
PROJECT_CONFIG_FILE_NAME = "project_config.yaml"
PROJECT_CONFIG_FILE_NAMES = (
    "project_config.yaml",
    "project_config.yml",
    "project_config.json",
)


class ProjectConfigManager:
    """Loads and saves :class:`ProjectConfig` for one project directory."""

    def __init__(self, project_path: Path) -> None:
        self._config_dir = project_path / PROJECT_CONFIG_DIR
        self._config_path = self._resolve_config_path(self._config_dir)
        self._config: ProjectConfig | None = None

    @staticmethod
    def _resolve_config_path(config_dir: Path) -> Path:
        """Prefer YAML; fall back to JSON when only a JSON file exists."""
        for name in PROJECT_CONFIG_FILE_NAMES:
            candidate = config_dir / name
            if candidate.is_file():
                return candidate
        return config_dir / PROJECT_CONFIG_FILE_NAME

    @property
    def config_path(self) -> Path:
        return self._config_path

    @property
    def config(self) -> ProjectConfig:
        if self._config is None:
            raise ConfigurationError(
                "Project configuration has not been loaded",
                code="PROJECT_CONFIG_NOT_LOADED",
            )
        return self._config

    def load(self) -> ProjectConfig:
        """Load project configuration, or validated defaults when the file is absent."""
        if not self._config_path.exists():
            self._config = ProjectConfig()
            return self._config

        try:
            text = self._config_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigurationError(
                f"Cannot read project configuration file: {self._config_path}",
                code="PROJECT_CONFIG_READ_ERROR",
                context={"error": str(exc)},
            ) from exc

        data = self._parse(text, self._config_path.suffix)
        self._config = self._validate(data)
        return self._config

    def save(self, config: ProjectConfig | None = None) -> None:
        """Persist project configuration atomically."""
        config = config or self.config
        data = config.model_dump()
        atomic_write_text(
            self._config_path,
            yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        )
        self._config = config

    # -- internals --------------------------------------------------------

    @staticmethod
    def _parse(text: str, suffix: str) -> dict[str, Any]:
        try:
            data = json.loads(text) if suffix.lower() == ".json" else yaml.safe_load(text)
        except (yaml.YAMLError, json.JSONDecodeError) as exc:
            raise ConfigurationError(
                "Invalid project configuration syntax",
                code="PROJECT_CONFIG_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise ConfigurationError(
                "Project configuration root must be a mapping",
                code="PROJECT_CONFIG_INVALID_ROOT",
            )
        return data

    @staticmethod
    def _validate(data: dict[str, Any]) -> ProjectConfig:
        version = data.get("schema_version", PROJECT_CONFIG_SCHEMA_VERSION)
        if version != PROJECT_CONFIG_SCHEMA_VERSION:
            raise ConfigurationError(
                f"Unsupported project configuration schema version: {version}",
                code="PROJECT_CONFIG_SCHEMA_UNSUPPORTED",
                context={"supported": PROJECT_CONFIG_SCHEMA_VERSION},
            )
        try:
            return ProjectConfig.model_validate(data)
        except ValidationError as exc:
            raise ConfigurationError(
                "Project configuration validation failed",
                code="PROJECT_CONFIG_VALIDATION_ERROR",
                context={"errors": exc.errors(include_url=False)},
            ) from exc
