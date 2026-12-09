"""Unit tests for project-scoped configuration (DEF-01 remediation)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.core.exceptions import ConfigurationError
from tinyml.infrastructure.config.project_config_manager import (
    PROJECT_CONFIG_FILE_NAME,
    ProjectConfigManager,
)
from tinyml.infrastructure.config.schema import ProjectConfig


def test_missing_file_yields_defaults(tmp_path: Path) -> None:
    manager = ProjectConfigManager(tmp_path)

    config = manager.load()

    assert isinstance(config, ProjectConfig)
    assert config.schema_version == 1
    assert config.default_target_id is None
    assert config.notes == ""


def test_load_yaml(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / PROJECT_CONFIG_FILE_NAME).write_text(
        "schema_version: 1\ndefault_target_id: stm32f407-discovery-sample\nnotes: hello\n"
    )
    manager = ProjectConfigManager(tmp_path)

    config = manager.load()

    assert config.default_target_id == "stm32f407-discovery-sample"
    assert config.notes == "hello"


def test_load_json(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "project_config.json").write_text(
        '{"schema_version": 1, "default_runtime": "tflite-micro"}'
    )
    manager = ProjectConfigManager(tmp_path)

    config = manager.load()

    assert config.default_runtime == "tflite-micro"


def test_invalid_yaml_raises(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / PROJECT_CONFIG_FILE_NAME).write_text("key: [unclosed")
    manager = ProjectConfigManager(tmp_path)

    with pytest.raises(ConfigurationError, match="Invalid project configuration syntax"):
        manager.load()


def test_unsupported_schema_version_raises(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / PROJECT_CONFIG_FILE_NAME).write_text("schema_version: 99\n")
    manager = ProjectConfigManager(tmp_path)

    with pytest.raises(ConfigurationError, match="Unsupported project configuration schema"):
        manager.load()


def test_validation_error_raises(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / PROJECT_CONFIG_FILE_NAME).write_text(
        "schema_version: 1\ndefault_target_id: 123\n"
    )
    manager = ProjectConfigManager(tmp_path)

    with pytest.raises(ConfigurationError, match="validation failed"):
        manager.load()


def test_failed_parse_does_not_overwrite_file(tmp_path: Path) -> None:
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    original = "key: [unclosed"
    (config_dir / PROJECT_CONFIG_FILE_NAME).write_text(original)
    manager = ProjectConfigManager(tmp_path)

    with pytest.raises(ConfigurationError):
        manager.load()

    assert (config_dir / PROJECT_CONFIG_FILE_NAME).read_text() == original


def test_save_and_reload(tmp_path: Path) -> None:
    manager = ProjectConfigManager(tmp_path)
    config = manager.load()
    config.default_target_id = "esp32s3-sample"
    config.notes = "saved"

    manager.save(config)

    reloaded = ProjectConfigManager(tmp_path).load()
    assert reloaded.default_target_id == "esp32s3-sample"
    assert reloaded.notes == "saved"


def test_config_not_loaded_raises(tmp_path: Path) -> None:
    manager = ProjectConfigManager(tmp_path)

    with pytest.raises(ConfigurationError, match="has not been loaded"):
        _ = manager.config
