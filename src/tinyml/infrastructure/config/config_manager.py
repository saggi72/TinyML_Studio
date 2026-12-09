"""Configuration manager: load, validate and persist application configuration.

Rules:

- Invalid configuration is reported with a clear error; the original file is never
  overwritten by a failed parse.
- Missing configuration file yields validated defaults.
- YAML is preferred for human-edited configuration; JSON is also supported.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from tinyml.core.exceptions import ConfigurationError
from tinyml.infrastructure.config.schema import CONFIG_SCHEMA_VERSION, AppConfig
from tinyml.infrastructure.storage.atomic_file import atomic_write_text

CONFIG_FILE_NAME = "config.yaml"
CONFIG_FILE_NAMES = ("config.yaml", "config.yml", "config.json")


class ConfigManager:
    """Loads and saves :class:`AppConfig`."""

    def __init__(self, config_dir: Path) -> None:
        self._config_dir = config_dir
        self._config_path = self._resolve_config_path(config_dir)
        self._config: AppConfig | None = None

    @staticmethod
    def _resolve_config_path(config_dir: Path) -> Path:
        """Prefer YAML; fall back to JSON when only a JSON file exists."""
        for name in CONFIG_FILE_NAMES:
            candidate = config_dir / name
            if candidate.is_file():
                return candidate
        return config_dir / CONFIG_FILE_NAME

    @property
    def config_path(self) -> Path:
        return self._config_path

    @property
    def config(self) -> AppConfig:
        if self._config is None:
            raise ConfigurationError("Configuration has not been loaded", code="CONFIG_NOT_LOADED")
        return self._config

    def load(self) -> AppConfig:
        """Load configuration from disk, or validated defaults when the file is absent."""
        if not self._config_path.exists():
            self._config = AppConfig()
            return self._config

        try:
            text = self._config_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigurationError(
                f"Cannot read configuration file: {self._config_path}",
                code="CONFIG_READ_ERROR",
                context={"error": str(exc)},
            ) from exc

        data = self._parse(text, self._config_path.suffix)
        self._config = self._validate(data)
        return self._config

    def save(self, config: AppConfig | None = None) -> None:
        """Persist configuration atomically."""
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
                "Invalid configuration syntax",
                code="CONFIG_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise ConfigurationError(
                "Configuration root must be a mapping",
                code="CONFIG_INVALID_ROOT",
            )
        return data

    @staticmethod
    def _validate(data: dict[str, Any]) -> AppConfig:
        version = data.get("schema_version", CONFIG_SCHEMA_VERSION)
        if version != CONFIG_SCHEMA_VERSION:
            raise ConfigurationError(
                f"Unsupported configuration schema version: {version}",
                code="CONFIG_SCHEMA_UNSUPPORTED",
                context={"supported": CONFIG_SCHEMA_VERSION},
            )
        try:
            return AppConfig.model_validate(data)
        except ValidationError as exc:
            raise ConfigurationError(
                "Configuration validation failed",
                code="CONFIG_VALIDATION_ERROR",
                context={"errors": exc.errors(include_url=False)},
            ) from exc
