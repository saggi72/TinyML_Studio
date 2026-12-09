"""Plugin registry: metadata registration, enable/disable and compatibility checks."""

from __future__ import annotations

from tinyml.core.exceptions import PluginError
from tinyml.plugins.plugin_manifest import PLUGIN_API_VERSION, PluginManifest


class PluginRegistry:
    """In-memory registry of plugin manifests.

    Phase 01 stores metadata only. Enabling a plugin flips a flag; it never imports or
    executes plugin code.
    """

    def __init__(self, api_version: str = PLUGIN_API_VERSION) -> None:
        self._api_version = api_version
        self._manifests: dict[str, PluginManifest] = {}

    def register(self, manifest: PluginManifest) -> None:
        """Validate and register a manifest."""
        self._validate(manifest)
        if manifest.plugin_id in self._manifests:
            raise PluginError(
                f"Duplicate plugin id: {manifest.plugin_id}",
                code="DUPLICATE_PLUGIN",
            )
        self._manifests[manifest.plugin_id] = manifest

    def get(self, plugin_id: str) -> PluginManifest:
        try:
            return self._manifests[plugin_id]
        except KeyError as exc:
            raise PluginError(
                f"Unknown plugin: {plugin_id}",
                code="PLUGIN_NOT_FOUND",
            ) from exc

    def list_manifests(self) -> list[PluginManifest]:
        return sorted(self._manifests.values(), key=lambda m: m.plugin_id)

    def set_enabled(self, plugin_id: str, enabled: bool) -> PluginManifest:
        """Enable/disable plugin metadata (does not load code)."""
        manifest = self.get(plugin_id)
        updated = PluginManifest(
            plugin_id=manifest.plugin_id,
            name=manifest.name,
            version=manifest.version,
            api_version=manifest.api_version,
            entrypoint=manifest.entrypoint,
            category=manifest.category,
            dependencies=manifest.dependencies,
            capabilities=manifest.capabilities,
            enabled=enabled,
            permissions=manifest.permissions,
        )
        self._manifests[plugin_id] = updated
        return updated

    def check_dependency_conflicts(self) -> list[str]:
        """Return plugin ids whose declared dependencies are not registered."""
        known = set(self._manifests)
        conflicts: list[str] = []
        for manifest in self._manifests.values():
            missing = [dep for dep in manifest.dependencies if dep not in known]
            if missing:
                conflicts.append(f"{manifest.plugin_id} -> missing: {', '.join(missing)}")
        return conflicts

    def __len__(self) -> int:
        return len(self._manifests)

    # -- internals --------------------------------------------------------

    def _validate(self, manifest: PluginManifest) -> None:
        for attr in ("plugin_id", "name", "version", "entrypoint"):
            if not getattr(manifest, attr):
                raise PluginError(
                    f"Plugin manifest missing required field: {attr}",
                    code="PLUGIN_MANIFEST_INVALID",
                )
        if manifest.api_version != self._api_version:
            raise PluginError(
                f"Plugin {manifest.plugin_id} requires API {manifest.api_version}, "
                f"supported: {self._api_version}",
                code="PLUGIN_API_INCOMPATIBLE",
            )
