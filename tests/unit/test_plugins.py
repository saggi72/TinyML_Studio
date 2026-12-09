"""Unit tests for plugin foundation."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.adapters.plugins.manifest_loader import PluginManifestLoader
from tinyml.core.exceptions import PluginError
from tinyml.plugins.plugin_manifest import PluginCategory, PluginManifest
from tinyml.plugins.plugin_registry import PluginRegistry


def _manifest(plugin_id: str = "demo.plugin", **overrides) -> PluginManifest:  # noqa: ANN003
    data = {
        "plugin_id": plugin_id,
        "name": "Demo Plugin",
        "version": "1.0.0",
        "api_version": "1.0",
        "entrypoint": "demo.plugin:Plugin",
        "category": "processing",
    }
    data.update(overrides)
    return PluginManifest.from_dict(data)


def test_manifest_parsing() -> None:
    manifest = _manifest()
    assert manifest.category == PluginCategory.PROCESSING
    assert manifest.enabled is False


def test_manifest_missing_field_raises() -> None:
    with pytest.raises(KeyError):
        PluginManifest.from_dict({"plugin_id": "x"})


def test_registry_register_and_list() -> None:
    registry = PluginRegistry()
    registry.register(_manifest("a"))
    registry.register(_manifest("b"))

    assert [m.plugin_id for m in registry.list_manifests()] == ["a", "b"]


def test_registry_duplicate_rejected() -> None:
    registry = PluginRegistry()
    registry.register(_manifest("a"))

    with pytest.raises(PluginError, match="Duplicate"):
        registry.register(_manifest("a"))


def test_api_incompatibility_rejected() -> None:
    registry = PluginRegistry()

    with pytest.raises(PluginError, match="API"):
        registry.register(_manifest(api_version="99.0"))


def test_enable_disable_metadata() -> None:
    registry = PluginRegistry()
    registry.register(_manifest("a"))

    assert registry.set_enabled("a", True).enabled is True
    assert registry.get("a").enabled is True
    assert registry.set_enabled("a", False).enabled is False


def test_dependency_conflicts_reported() -> None:
    registry = PluginRegistry()
    registry.register(_manifest("a", dependencies=["missing.plugin"]))

    conflicts = registry.check_dependency_conflicts()

    assert conflicts and "missing.plugin" in conflicts[0]


def test_discover_manifests(tmp_path: Path) -> None:
    plugin_dir = tmp_path / "demo"
    plugin_dir.mkdir()
    (plugin_dir / "plugin.yaml").write_text(
        "plugin_id: demo.plugin\n"
        "name: Demo\n"
        "version: 1.0.0\n"
        "api_version: '1.0'\n"
        "entrypoint: demo:Plugin\n"
        "category: dataset\n"
    )

    manifests = PluginManifestLoader().discover(tmp_path)

    assert len(manifests) == 1
    assert manifests[0].plugin_id == "demo.plugin"


def test_discover_invalid_manifest_raises(tmp_path: Path) -> None:
    plugin_dir = tmp_path / "bad"
    plugin_dir.mkdir()
    (plugin_dir / "plugin.yaml").write_text("plugin_id: only\n")

    with pytest.raises(PluginError, match="Invalid plugin manifest"):
        PluginManifestLoader().discover(tmp_path)
