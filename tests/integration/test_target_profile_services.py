"""Integration tests for ADP-M01 application services and reference profiles."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from tinyml.application.hardware.capability_service import CapabilityService
from tinyml.application.hardware.target_profile_manager import TargetProfileManager
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.domain.hardware import (
    ArchitectureProfile,
    CapabilityResolver,
    ExecutionMode,
    FamilyProfile,
    StorageMode,
    TargetProfileValidator,
    VerificationStatus,
    build_target_from_hierarchy,
)
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.repositories.hardware_repository import SqliteHardwareRepository

PROFILES_DIR = Path(__file__).resolve().parents[2] / "profiles" / "mcu" / "hierarchy"


@pytest.fixture()
def services(tmp_path: Path):
    database = Database(tmp_path / "svc.db")
    database.initialize()
    repository = SqliteHardwareRepository(database)
    bus = EventBus()
    manager = TargetProfileManager(repository, TargetProfileValidator(), bus)
    capability = CapabilityService(CapabilityResolver(), bus)
    yield {"manager": manager, "capability": capability, "bus": bus, "repository": repository}
    database.dispose()


def _load(kind: str, name: str) -> dict:
    return yaml.safe_load((PROFILES_DIR / name).read_text(encoding="utf-8"))


# -- manager ------------------------------------------------------------------


def test_manager_create_and_get(services) -> None:
    manager = services["manager"]
    profile = ArchitectureProfile(architecture_id="a", name="A")

    manager.create_profile(profile)

    assert manager.get_profile("architecture", "a") == profile


def test_manager_events(services) -> None:
    manager = services["manager"]
    seen: list[str] = []
    services["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    manager.create_profile(ArchitectureProfile(architecture_id="a", name="A"))
    manager.update_profile(ArchitectureProfile(architecture_id="a", name="A2"))
    manager.delete_profile("architecture", "a")

    assert EventType.TARGET_PROFILE_CREATED in seen
    assert EventType.TARGET_PROFILE_UPDATED in seen
    assert EventType.TARGET_PROFILE_DELETED in seen


def test_manager_validate_emits_event(services) -> None:
    manager = services["manager"]
    seen: list[str] = []
    services["bus"].subscribe("*", lambda e: seen.append(e.event_type))

    report = manager.validate_profile(ArchitectureProfile(architecture_id="a", name="A"))

    assert report.is_valid
    assert EventType.TARGET_PROFILE_VALIDATED in seen


def test_manager_unknown_kind_rejected(services) -> None:
    from tinyml.core.exceptions import HardwareHierarchyError

    with pytest.raises(HardwareHierarchyError, match="Unknown profile kind"):
        services["manager"].get_profile("bogus", "x")


def test_manager_export_import_roundtrip(services, tmp_path: Path) -> None:
    manager = services["manager"]
    profile = ArchitectureProfile(architecture_id="a", name="A", word_size_bits=32)
    manager.create_profile(profile)
    path = tmp_path / "arch.yaml"

    manager.export_profile(profile, path)
    manager.delete_profile("architecture", "a")
    imported = manager.import_profile("architecture", path)

    # Timestamps are refreshed on save; compare business fields.
    assert imported.architecture_id == profile.architecture_id
    assert imported.name == profile.name
    assert imported.word_size_bits == profile.word_size_bits
    assert manager.get_profile("architecture", "a").architecture_id == "a"


def test_manager_import_json(services, tmp_path: Path) -> None:
    manager = services["manager"]
    profile = FamilyProfile(family_id="f", name="F", architecture_id="a")
    path = tmp_path / "family.json"

    manager.export_profile(profile, path)
    imported = manager.import_profile("family", path)

    assert imported.family_id == "f"


def test_manager_import_invalid_file(services, tmp_path: Path) -> None:
    from tinyml.core.exceptions import HardwareHierarchyError

    path = tmp_path / "bad.yaml"
    path.write_text("not: [valid", encoding="utf-8")

    with pytest.raises(HardwareHierarchyError, match="Cannot read profile file"):
        services["manager"].import_profile("architecture", path)


# -- reference profiles -------------------------------------------------------


def test_stm32_reference_hierarchy_resolves(services) -> None:
    manager = services["manager"]
    architecture = manager.import_profile(
        "architecture", PROFILES_DIR / "stm32f407_architecture.yaml"
    )
    family = manager.import_profile("family", PROFILES_DIR / "stm32f4_family.yaml")
    chip = manager.import_profile("chip", PROFILES_DIR / "stm32f407vg_chip.yaml")
    board = manager.import_profile("board", PROFILES_DIR / "stm32f407_discovery_board.yaml")

    target = build_target_from_hierarchy(
        "stm32f407-discovery-target", "STM32F407 Discovery", architecture, family, chip, board
    )
    manager.create_profile(target)

    report = CapabilityResolver().resolve_target(target, architecture, family, chip, board)

    assert report.get("frequency_hz").resolved_value == 168_000_000
    assert report.get("fpu").resolved_value is True
    assert report.get("internal_ram_bytes").resolved_value == 196_608
    assert report.get("internal_flash_bytes").resolved_value == 1_048_576
    # Board does not expose Ethernet (no PHY fitted).
    assert "ETHERNET" not in report.get("communication_interfaces").resolved_value
    # FreeRTOS is not claimed for this profile.
    assert report.get("execution_modes").resolved_value == ("BARE_METAL",)


def test_stm32_reference_validates(services) -> None:
    manager = services["manager"]
    architecture = manager.import_profile(
        "architecture", PROFILES_DIR / "stm32f407_architecture.yaml"
    )
    family = manager.import_profile("family", PROFILES_DIR / "stm32f4_family.yaml")
    chip = manager.import_profile("chip", PROFILES_DIR / "stm32f407vg_chip.yaml")
    board = manager.import_profile("board", PROFILES_DIR / "stm32f407_discovery_board.yaml")

    assert manager.validate_profile(architecture).is_valid
    assert manager.validate_profile(family).is_valid
    assert manager.validate_profile(chip).is_valid
    assert manager.validate_profile(board).is_valid


def test_esp32_reference_hierarchy_resolves(services) -> None:
    manager = services["manager"]
    architecture = manager.import_profile(
        "architecture", PROFILES_DIR / "esp32s3_architecture.yaml"
    )
    family = manager.import_profile("family", PROFILES_DIR / "esp32s3_family.yaml")
    chip = manager.import_profile("chip", PROFILES_DIR / "esp32s3_chip.yaml")
    board = manager.import_profile("board", PROFILES_DIR / "esp32s3_devkitc1_board.yaml")

    target = build_target_from_hierarchy(
        "esp32s3-devkitc1-target", "ESP32-S3 DevKitC-1", architecture, family, chip, board
    )

    report = CapabilityResolver().resolve_target(target, architecture, family, chip, board)

    assert report.get("frequency_hz").resolved_value == 240_000_000
    assert report.get("core_count").resolved_value == 2
    assert report.get("internal_ram_bytes").resolved_value == 524_288
    # FPU is not verified for this profile.
    assert report.get("fpu").resolved_value is None
    assert report.get("fpu").resolution_status.value == "UNKNOWN"


def test_reference_profiles_do_not_fabricate_values() -> None:
    """Unverified fields must stay null in the reference files."""
    stm32 = _load("chip", "stm32f407vg_chip.yaml")
    esp32 = _load("chip", "esp32s3_chip.yaml")

    assert stm32["memory"]["application_ram_budget_bytes"] is None
    assert stm32["runtime_capabilities"] == []
    assert esp32["cpu"]["fpu"] is None
    assert esp32["memory"]["external_ram_bytes"] is None
    assert esp32["runtime_capabilities"] == []


# -- capability service -------------------------------------------------------


def test_capability_service_checks(services) -> None:
    manager = services["manager"]
    capability = services["capability"]
    architecture = manager.import_profile(
        "architecture", PROFILES_DIR / "stm32f407_architecture.yaml"
    )
    family = manager.import_profile("family", PROFILES_DIR / "stm32f4_family.yaml")
    chip = manager.import_profile("chip", PROFILES_DIR / "stm32f407vg_chip.yaml")
    board = manager.import_profile("board", PROFILES_DIR / "stm32f407_discovery_board.yaml")
    target = build_target_from_hierarchy("t", "T", architecture, family, chip, board)
    report = CapabilityResolver().resolve_target(target, architecture, family, chip, board)

    assert capability.check_execution_mode(report, ExecutionMode.BARE_METAL) is True
    assert capability.check_execution_mode(report, ExecutionMode.FREERTOS) is False
    assert capability.check_storage_mode(report, StorageMode.EMBEDDED_MODEL) is True
    assert capability.check_toolchain_support(report, "arm-none-eabi-gcc") is True
    assert capability.check_runtime_metadata(report, "tflite-micro") is False


def test_capability_service_compare_targets(services) -> None:
    manager = services["manager"]
    capability = services["capability"]
    architecture = manager.import_profile(
        "architecture", PROFILES_DIR / "stm32f407_architecture.yaml"
    )
    family = manager.import_profile("family", PROFILES_DIR / "stm32f4_family.yaml")
    chip = manager.import_profile("chip", PROFILES_DIR / "stm32f407vg_chip.yaml")
    board = manager.import_profile("board", PROFILES_DIR / "stm32f407_discovery_board.yaml")
    target = build_target_from_hierarchy("t", "T", architecture, family, chip, board)
    report = CapabilityResolver().resolve_target(target, architecture, family, chip, board)

    differences = capability.compare_targets(report, report)

    assert differences == {}


def test_capability_resolved_event(services) -> None:
    manager = services["manager"]
    capability = services["capability"]
    seen: list[str] = []
    services["bus"].subscribe("*", lambda e: seen.append(e.event_type))
    architecture = manager.import_profile(
        "architecture", PROFILES_DIR / "stm32f407_architecture.yaml"
    )
    family = manager.import_profile("family", PROFILES_DIR / "stm32f4_family.yaml")
    chip = manager.import_profile("chip", PROFILES_DIR / "stm32f407vg_chip.yaml")
    target = build_target_from_hierarchy("t", "T", architecture, family, chip, None)
    report = CapabilityResolver().resolve_target(target, architecture, family, chip, None)

    capability.resolve_and_emit(target, report)

    assert EventType.TARGET_CAPABILITY_RESOLVED in seen


# -- verification status ------------------------------------------------------


def test_reference_verification_status_is_honest() -> None:
    stm32 = _load("chip", "stm32f407vg_chip.yaml")
    esp32 = _load("chip", "esp32s3_chip.yaml")

    assert stm32["verification_status"] == VerificationStatus.PARTIALLY_VERIFIED.value
    assert esp32["verification_status"] == VerificationStatus.PARTIALLY_VERIFIED.value
    assert stm32["last_verified_at"] is None
    assert esp32["last_verified_at"] is None
