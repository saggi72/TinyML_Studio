"""Plugin foundation: manifests, base class and registry."""

from tinyml.plugins.plugin_base import PluginBase
from tinyml.plugins.plugin_manifest import PluginCategory, PluginManifest
from tinyml.plugins.plugin_registry import PluginRegistry

__all__ = ["PluginBase", "PluginCategory", "PluginManifest", "PluginRegistry"]
