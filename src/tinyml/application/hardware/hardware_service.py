"""Hardware profile use cases: load profiles into the registry and query them."""

from __future__ import annotations

from pathlib import Path

from tinyml.adapters.hardware.profile_loader import HardwareProfileLoader
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.domain.hardware.profile import HardwareCategory, HardwareProfile
from tinyml.domain.hardware.registry import HardwareProfileRegistry


class HardwareService:
    """Coordinates hardware profile loading and queries."""

    def __init__(
        self,
        registry: HardwareProfileRegistry,
        loader: HardwareProfileLoader,
        event_bus: EventBus,
    ) -> None:
        self._registry = registry
        self._loader = loader
        self._event_bus = event_bus

    def load_profile(self, path: Path) -> HardwareProfile:
        """Load, validate and register a single profile file."""
        profile = self._loader.load(path)
        self._registry.register(profile)
        self._event_bus.emit(
            EventType.HARDWARE_PROFILE_LOADED,
            {"target_id": profile.target_id, "board_name": profile.board_name},
            source="hardware_service",
        )
        return profile

    def load_directory(self, directory: Path) -> list[HardwareProfile]:
        """Load every profile file in ``directory`` (non-recursive)."""
        loaded: list[HardwareProfile] = []
        for profile in self._loader.load_directory(directory):
            self._registry.register(profile)
            loaded.append(profile)
            self._event_bus.emit(
                EventType.HARDWARE_PROFILE_LOADED,
                {"target_id": profile.target_id, "board_name": profile.board_name},
                source="hardware_service",
            )
        return loaded

    def list_profiles(self, category: HardwareCategory | None = None) -> list[HardwareProfile]:
        return self._registry.list_profiles(category)

    def get_profile(self, target_id: str) -> HardwareProfile:
        return self._registry.get(target_id)
