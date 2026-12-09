"""Plugin manifest discovery adapter.

Scans a directory for ``plugin.yaml``/``plugin.json`` manifest files and parses them.
Scanning never imports or executes plugin code.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from tinyml.core.exceptions import PluginError
from tinyml.plugins.plugin_manifest import PluginManifest

MANIFEST_FILE_NAMES = ("plugin.yaml", "plugin.yml", "plugin.json")


class PluginManifestLoader:
    """Discovers and parses plugin manifests."""

    def load_manifest(self, path: Path) -> PluginManifest:
        try:
            text = path.read_text(encoding="utf-8")
            data: Any = json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)
        except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
            raise PluginError(
                f"Cannot parse plugin manifest: {path}",
                code="PLUGIN_MANIFEST_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc
        if not isinstance(data, dict):
            raise PluginError(
                f"Plugin manifest root must be a mapping: {path}",
                code="PLUGIN_MANIFEST_INVALID",
            )
        try:
            return PluginManifest.from_dict(data)
        except (KeyError, ValueError, TypeError) as exc:
            raise PluginError(
                f"Invalid plugin manifest: {path}",
                code="PLUGIN_MANIFEST_INVALID",
                context={"error": str(exc)},
            ) from exc

    def discover(self, plugins_dir: Path) -> list[PluginManifest]:
        """Find manifests one level below ``plugins_dir`` (``<dir>/<plugin>/plugin.yaml``)."""
        if not plugins_dir.is_dir():
            return []
        manifests: list[PluginManifest] = []
        for child in sorted(plugins_dir.iterdir()):
            if not child.is_dir():
                continue
            for name in MANIFEST_FILE_NAMES:
                candidate = child / name
                if candidate.is_file():
                    manifests.append(self.load_manifest(candidate))
                    break
        return manifests
