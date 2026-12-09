"""Unit tests for the configuration manager."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.core.exceptions import ConfigurationError
from tinyml.infrastructure.config.config_manager import CONFIG_FILE_NAME, ConfigManager
from tinyml.infrastructure.config.schema import AppConfig


def test_missing_file_yields_defaults(tmp_path: Path) -> None:
    manager = ConfigManager(tmp_path)

    config = manager.load()

    assert isinstance(config, AppConfig)
    assert config.schema_version == 1
    assert config.task_max_threads == 4


def test_load_yaml(tmp_path: Path) -> None:
    (tmp_path / CONFIG_FILE_NAME).write_text(
        "schema_version: 1\ntask_max_threads: 8\nlogging:\n  level: DEBUG\n"
    )
    manager = ConfigManager(tmp_path)

    config = manager.load()

    assert config.task_max_threads == 8
    assert config.logging.level == "DEBUG"


def test_load_json(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text('{"schema_version": 1, "task_max_threads": 2}')
    manager = ConfigManager(tmp_path)

    config = manager.load()

    assert config.task_max_threads == 2


def test_invalid_yaml_raises(tmp_path: Path) -> None:
    (tmp_path / CONFIG_FILE_NAME).write_text("key: [unclosed")
    manager = ConfigManager(tmp_path)

    with pytest.raises(ConfigurationError, match="Invalid configuration syntax"):
        manager.load()


def test_schema_validation_error_raises(tmp_path: Path) -> None:
    (tmp_path / CONFIG_FILE_NAME).write_text("schema_version: 1\ntask_max_threads: -5\n")
    manager = ConfigManager(tmp_path)

    with pytest.raises(ConfigurationError, match="validation failed"):
        manager.load()


def test_unsupported_schema_version_raises(tmp_path: Path) -> None:
    (tmp_path / CONFIG_FILE_NAME).write_text("schema_version: 99\n")
    manager = ConfigManager(tmp_path)

    with pytest.raises(ConfigurationError, match="Unsupported configuration schema version"):
        manager.load()


def test_failed_parse_does_not_overwrite_file(tmp_path: Path) -> None:
    original = "key: [unclosed"
    (tmp_path / CONFIG_FILE_NAME).write_text(original)
    manager = ConfigManager(tmp_path)

    with pytest.raises(ConfigurationError):
        manager.load()

    assert (tmp_path / CONFIG_FILE_NAME).read_text() == original


def test_save_and_reload(tmp_path: Path) -> None:
    manager = ConfigManager(tmp_path)
    config = manager.load()
    config.task_max_threads = 6

    manager.save(config)

    reloaded = ConfigManager(tmp_path).load()
    assert reloaded.task_max_threads == 6
