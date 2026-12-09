"""Unit tests for the hardware hierarchy domain model (ADP-M01)."""

from __future__ import annotations

import pytest

from tinyml.core.exceptions import HardwareHierarchyError
from tinyml.domain.hardware import (
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    CommunicationInterface,
    CpuCapabilities,
    Evidence,
    EvidenceBundle,
    ExecutionMode,
    FamilyProfile,
    MemoryCapabilities,
    RuntimeCapability,
    StorageMode,
    TargetProfile,
    TargetType,
    ToolchainCapability,
    VerificationStatus,
)


def _architecture(**overrides) -> ArchitectureProfile:  # noqa: ANN003
    data = {"architecture_id": "arm-cortex-m4", "name": "ARM Cortex-M4"}
    data.update(overrides)
    return ArchitectureProfile(**data)


def _family(**overrides) -> FamilyProfile:  # noqa: ANN003
    data = {"family_id": "stm32f4", "name": "STM32F4", "architecture_id": "arm-cortex-m4"}
    data.update(overrides)
    return FamilyProfile(**data)


def _chip(**overrides) -> ChipProfile:  # noqa: ANN003
    data = {
        "chip_id": "stm32f407vg",
        "manufacturer": "STMicroelectronics",
        "family_id": "stm32f4",
        "architecture_id": "arm-cortex-m4",
        "part_number": "STM32F407VGT6",
    }
    data.update(overrides)
    return ChipProfile(**data)


def _board(**overrides) -> BoardProfile:  # noqa: ANN003
    data = {
        "board_id": "stm32f407-discovery",
        "manufacturer": "STMicroelectronics",
        "name": "STM32F407 Discovery",
        "chip_id": "stm32f407vg",
    }
    data.update(overrides)
    return BoardProfile(**data)


# -- ArchitectureProfile ------------------------------------------------------


def test_architecture_defaults() -> None:
    profile = _architecture()

    assert profile.schema_version == 1
    assert profile.verification_status == VerificationStatus.NOT_VERIFIED
    assert profile.created_at.tzinfo is not None


def test_architecture_rejects_empty_id() -> None:
    with pytest.raises(HardwareHierarchyError, match="architecture_id"):
        _architecture(architecture_id="")


def test_architecture_rejects_non_positive_word_size() -> None:
    with pytest.raises(HardwareHierarchyError, match="word_size_bits"):
        _architecture(word_size_bits=0)


def test_architecture_roundtrip() -> None:
    profile = _architecture(instruction_set="ARMv7E-M", word_size_bits=32)

    assert ArchitectureProfile.from_dict(profile.to_dict()) == profile


# -- FamilyProfile ------------------------------------------------------------


def test_family_rejects_self_parent() -> None:
    with pytest.raises(HardwareHierarchyError, match="own parent"):
        _family(parent_family_id="stm32f4")


def test_family_roundtrip() -> None:
    profile = _family(parent_family_id=None, description="d")

    assert FamilyProfile.from_dict(profile.to_dict()) == profile


# -- ChipProfile --------------------------------------------------------------


def test_chip_requires_part_number() -> None:
    with pytest.raises(HardwareHierarchyError, match="part_number"):
        _chip(part_number="")


def test_chip_unknown_values_stay_none() -> None:
    chip = _chip()

    assert chip.cpu.frequency_hz is None
    assert chip.cpu.fpu is None
    assert chip.memory.internal_ram_bytes is None


def test_chip_roundtrip_with_capabilities() -> None:
    chip = _chip(
        cpu=CpuCapabilities(frequency_hz=168_000_000, fpu=True, core_count=1),
        memory=MemoryCapabilities(internal_ram_bytes=196_608, internal_flash_bytes=1_048_576),
        communication_interfaces=(CommunicationInterface.UART, CommunicationInterface.CAN),
        execution_modes=(ExecutionMode.BARE_METAL,),
        storage_modes=(StorageMode.EMBEDDED_MODEL,),
        toolchain_capabilities=(ToolchainCapability(compiler_id="arm-none-eabi-gcc"),),
        runtime_capabilities=(RuntimeCapability(runtime_id="tflite-micro"),),
    )

    restored = ChipProfile.from_dict(chip.to_dict())

    assert restored == chip


def test_cpu_capabilities_reject_non_positive() -> None:
    with pytest.raises(ValueError, match="frequency_hz"):
        CpuCapabilities(frequency_hz=0)


def test_memory_capabilities_reject_negative() -> None:
    with pytest.raises(ValueError, match="internal_ram_bytes"):
        MemoryCapabilities(internal_ram_bytes=-1)


def test_runtime_capability_requires_id() -> None:
    with pytest.raises(ValueError, match="runtime_id"):
        RuntimeCapability(runtime_id="")


def test_toolchain_capability_requires_id() -> None:
    with pytest.raises(ValueError, match="compiler_id"):
        ToolchainCapability(compiler_id="")


# -- BoardProfile -------------------------------------------------------------


def test_board_requires_chip_id() -> None:
    with pytest.raises(HardwareHierarchyError, match="chip_id"):
        _board(chip_id="")


def test_board_roundtrip() -> None:
    board = _board(
        peripherals=(CommunicationInterface.UART,),
        debug_interfaces=("ST-LINK/V2-A",),
        programming_interfaces=("SWD",),
    )

    assert BoardProfile.from_dict(board.to_dict()) == board


# -- TargetProfile ------------------------------------------------------------


def test_target_requires_references() -> None:
    with pytest.raises(HardwareHierarchyError, match="chip_id"):
        TargetProfile(
            target_id="t",
            name="T",
            target_type=TargetType.MCU,
            architecture_id="a",
            family_id="f",
            chip_id="",
        )


def test_target_rejects_invalid_profile_version() -> None:
    with pytest.raises(HardwareHierarchyError, match="profile_version"):
        TargetProfile(
            target_id="t",
            name="T",
            target_type=TargetType.MCU,
            architecture_id="a",
            family_id="f",
            chip_id="c",
            profile_version=0,
        )


def test_target_roundtrip() -> None:
    target = TargetProfile(
        target_id="t",
        name="T",
        target_type=TargetType.MCU,
        architecture_id="a",
        family_id="f",
        chip_id="c",
        board_id="b",
        supported_execution_modes=(ExecutionMode.BARE_METAL,),
        supported_storage_modes=(StorageMode.EMBEDDED_MODEL,),
    )

    assert TargetProfile.from_dict(target.to_dict()) == target


# -- Evidence -----------------------------------------------------------------


def test_evidence_requires_source_fields() -> None:
    with pytest.raises(ValueError, match="source_type"):
        Evidence(source_type="", source_name="x")
    with pytest.raises(ValueError, match="source_name"):
        Evidence(source_type="datasheet", source_name="")


def test_evidence_bundle_roundtrip() -> None:
    bundle = EvidenceBundle()
    bundle.add(Evidence(source_type="datasheet", source_name="DS8626", document_version="Rev 12"))

    restored = EvidenceBundle.from_list(bundle.to_list())

    assert restored.entries[0].source_name == "DS8626"
