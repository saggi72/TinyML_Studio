"""Unit tests for hardware target profiles."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.adapters.hardware.profile_loader import HardwareProfileLoader
from tinyml.core.exceptions import HardwareProfileError
from tinyml.domain.hardware.profile import (
    HardwareCategory,
    HardwareProfile,
    VerificationStatus,
)
from tinyml.domain.hardware.registry import HardwareProfileRegistry

PROFILES_DIR = Path(__file__).resolve().parents[2] / "profiles"


def _profile(
    target_id: str = "demo",
    category: HardwareCategory = HardwareCategory.MCU,
) -> HardwareProfile:
    return HardwareProfile(
        target_id=target_id,
        manufacturer="Demo",
        board_name="Demo Board",
        chip_name="DemoChip",
        category=category,
        architecture="ARM Cortex-M4",
    )


def test_load_sample_profile() -> None:
    loader = HardwareProfileLoader()

    profile = loader.load(PROFILES_DIR / "mcu" / "stm32f407_discovery_sample.yaml")

    assert profile.target_id == "stm32f407-discovery-sample"
    assert profile.category == HardwareCategory.MCU
    assert profile.verification_status == VerificationStatus.NOT_VERIFIED
    assert profile.ram_bytes is None  # unverified values stay null


def test_load_directory() -> None:
    profiles = HardwareProfileLoader().load_directory(PROFILES_DIR / "mcu")
    assert len(profiles) >= 2


def test_load_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(HardwareProfileError, match="not found"):
        HardwareProfileLoader().load(tmp_path / "missing.yaml")


def test_load_invalid_profile_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("target_id: only-id\n")

    with pytest.raises(HardwareProfileError, match="Invalid hardware profile"):
        HardwareProfileLoader().load(path)


def test_registry_register_and_query() -> None:
    registry = HardwareProfileRegistry()
    registry.register(_profile("a"))
    registry.register(_profile("b", HardwareCategory.EMBEDDED_LINUX))

    assert registry.get("a").target_id == "a"
    assert len(registry.list_profiles()) == 2
    assert len(registry.list_profiles(HardwareCategory.MCU)) == 1


def test_registry_duplicate_rejected() -> None:
    registry = HardwareProfileRegistry()
    registry.register(_profile("a"))

    with pytest.raises(HardwareProfileError, match="Duplicate"):
        registry.register(_profile("a"))


def test_registry_unknown_profile_raises() -> None:
    with pytest.raises(HardwareProfileError, match="Unknown"):
        HardwareProfileRegistry().get("missing")


def test_profile_roundtrip_dict() -> None:
    profile = _profile()

    restored = HardwareProfile.from_dict(profile.to_dict())

    assert restored == profile
