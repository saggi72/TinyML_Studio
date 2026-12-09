"""Hardware profile registry."""

from __future__ import annotations

from tinyml.core.exceptions import HardwareProfileError
from tinyml.domain.hardware.profile import HardwareCategory, HardwareProfile


class HardwareProfileRegistry:
    """In-memory registry of hardware target profiles keyed by ``target_id``."""

    def __init__(self) -> None:
        self._profiles: dict[str, HardwareProfile] = {}

    def register(self, profile: HardwareProfile) -> None:
        """Register a profile. Duplicate ``target_id`` values are rejected."""
        if profile.target_id in self._profiles:
            raise HardwareProfileError(
                f"Duplicate hardware profile target_id: {profile.target_id}",
                code="DUPLICATE_PROFILE",
            )
        self._profiles[profile.target_id] = profile

    def get(self, target_id: str) -> HardwareProfile:
        try:
            return self._profiles[target_id]
        except KeyError as exc:
            raise HardwareProfileError(
                f"Unknown hardware profile: {target_id}",
                code="PROFILE_NOT_FOUND",
            ) from exc

    def try_get(self, target_id: str) -> HardwareProfile | None:
        return self._profiles.get(target_id)

    def list_profiles(self, category: HardwareCategory | None = None) -> list[HardwareProfile]:
        profiles = list(self._profiles.values())
        if category is not None:
            profiles = [p for p in profiles if p.category == category]
        return sorted(profiles, key=lambda p: p.target_id)

    def __len__(self) -> int:
        return len(self._profiles)
