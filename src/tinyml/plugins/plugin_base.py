"""Plugin base class.

Plugins are opt-in: the registry only stores metadata until the user explicitly enables
and loads a plugin in a later phase. Phase 01 never imports plugin entrypoints.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from tinyml.plugins.plugin_manifest import PluginManifest


class PluginBase(ABC):
    """Contract every executable plugin must implement (execution arrives in Phase 11)."""

    @abstractmethod
    def manifest(self) -> PluginManifest:
        """Return the plugin manifest."""

    def on_load(self) -> None:  # noqa: B027 - intentional optional hook
        """Called when the plugin is explicitly loaded. Default: no-op."""

    def on_unload(self) -> None:  # noqa: B027 - intentional optional hook
        """Called when the plugin is unloaded. Default: no-op."""
