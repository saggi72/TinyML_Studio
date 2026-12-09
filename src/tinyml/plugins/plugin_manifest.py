"""Plugin manifest model and validation.

A manifest is pure metadata. Scanning manifests never imports or executes plugin code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

PLUGIN_API_VERSION = "1.0"


class PluginCategory(StrEnum):
    DATASET = "dataset"
    PROCESSING = "processing"
    MODEL = "model"
    TRAINING = "training"
    EVALUATION = "evaluation"
    DEPLOYMENT = "deployment"
    HARDWARE = "hardware"
    VISUALIZATION = "visualization"


@dataclass(frozen=True)
class PluginManifest:
    """Validated plugin manifest."""

    plugin_id: str
    name: str
    version: str
    api_version: str
    entrypoint: str
    category: PluginCategory
    dependencies: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    enabled: bool = False
    permissions: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PluginManifest:
        return cls(
            plugin_id=data["plugin_id"],
            name=data["name"],
            version=data["version"],
            api_version=data["api_version"],
            entrypoint=data["entrypoint"],
            category=PluginCategory(data["category"]),
            dependencies=list(data.get("dependencies", [])),
            capabilities=list(data.get("capabilities", [])),
            enabled=bool(data.get("enabled", False)),
            permissions=list(data.get("permissions", [])),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "plugin_id": self.plugin_id,
            "name": self.name,
            "version": self.version,
            "api_version": self.api_version,
            "entrypoint": self.entrypoint,
            "category": self.category.value,
            "dependencies": self.dependencies,
            "capabilities": self.capabilities,
            "enabled": self.enabled,
            "permissions": self.permissions,
        }
