"""Unit tests for hardware hierarchy validation (ADP-M01)."""

from __future__ import annotations

from tinyml.domain.hardware import (
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    CommunicationInterface,
    FamilyProfile,
    MemoryCapabilities,
    Severity,
    TargetProfile,
    TargetProfileValidator,
    TargetType,
    VerificationStatus,
)


def _architecture() -> ArchitectureProfile:
    return ArchitectureProfile(architecture_id="arm-cortex-m4", name="ARM Cortex-M4")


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
        "board_id": "b1",
        "manufacturer": "ST",
        "name": "Board",
        "chip_id": "stm32f407vg",
    }
    data.update(overrides)
    return BoardProfile(**data)


def test_valid_architecture() -> None:
    report = TargetProfileValidator().validate_architecture(_architecture())
    assert report.is_valid


def test_verified_without_evidence_warns() -> None:
    profile = ArchitectureProfile(
        architecture_id="a",
        name="A",
        verification_status=VerificationStatus.VERIFIED,
    )

    report = TargetProfileValidator().validate_architecture(profile)

    assert report.is_valid  # warning only
    assert any(i.error_code == "EVIDENCE_MISSING" for i in report.issues)


def test_family_missing_architecture() -> None:
    report = TargetProfileValidator().validate_family(_family(), architecture=None)

    assert not report.is_valid
    assert any(i.error_code == "MISSING_ARCHITECTURE" for i in report.issues)


def test_family_missing_parent() -> None:
    report = TargetProfileValidator().validate_family(
        _family(parent_family_id="missing"), architecture=_architecture(), known_families={}
    )

    assert any(i.error_code == "MISSING_PARENT_FAMILY" for i in report.issues)


def test_family_cycle_detected() -> None:
    a = _family(family_id="a", parent_family_id="b")
    b = _family(family_id="b", parent_family_id="a")

    report = TargetProfileValidator().validate_family(
        a, architecture=_architecture(), known_families={"a": a, "b": b}
    )

    assert any(i.error_code == "INHERITANCE_CYCLE" for i in report.issues)
    assert any(i.severity == Severity.CRITICAL for i in report.issues)


def test_chip_missing_family() -> None:
    report = TargetProfileValidator().validate_chip(
        _chip(), architecture=_architecture(), family=None
    )

    assert any(i.error_code == "MISSING_FAMILY" for i in report.issues)


def test_chip_family_architecture_mismatch() -> None:
    family = _family(architecture_id="other-arch")

    report = TargetProfileValidator().validate_chip(
        _chip(), architecture=_architecture(), family=family
    )

    assert any(i.error_code == "CHIP_FAMILY_ARCHITECTURE_MISMATCH" for i in report.issues)


def test_board_missing_chip() -> None:
    report = TargetProfileValidator().validate_board(_board(), chip=None)

    assert any(i.error_code == "MISSING_CHIP" for i in report.issues)


def test_board_unsupported_interface() -> None:
    chip = _chip(communication_interfaces=(CommunicationInterface.UART,))
    board = _board(
        communication_interfaces=(CommunicationInterface.UART, CommunicationInterface.ETHERNET)
    )

    report = TargetProfileValidator().validate_board(board, chip)

    assert any(i.error_code == "BOARD_UNSUPPORTED_INTERFACE" for i in report.issues)


def test_board_memory_exceeds_chip() -> None:
    chip = _chip(memory=MemoryCapabilities(internal_ram_bytes=196_608))
    board = _board(memory=MemoryCapabilities(internal_ram_bytes=262_144))

    report = TargetProfileValidator().validate_board(board, chip)

    assert any(i.error_code == "BOARD_MEMORY_EXCEEDS_CHIP" for i in report.issues)


def test_target_missing_references() -> None:
    target = TargetProfile(
        target_id="t",
        name="T",
        target_type=TargetType.MCU,
        architecture_id="a",
        family_id="f",
        chip_id="c",
    )

    report = TargetProfileValidator().validate_target(target, None, None, None, None)

    assert not report.is_valid
    assert len([i for i in report.issues if i.error_code == "MISSING_REFERENCE"]) == 3


def test_target_board_chip_mismatch() -> None:
    chip = _chip()
    board = _board(chip_id="other-chip")
    target = TargetProfile(
        target_id="t",
        name="T",
        target_type=TargetType.MCU,
        architecture_id="arm-cortex-m4",
        family_id="stm32f4",
        chip_id="stm32f407vg",
        board_id="b1",
    )

    report = TargetProfileValidator().validate_target(
        target, _architecture(), _family(), chip, board
    )

    assert any(i.error_code == "BOARD_CHIP_MISMATCH" for i in report.issues)


def test_issue_serialization() -> None:
    report = TargetProfileValidator().validate_family(_family(), architecture=None)

    data = report.to_dict()

    assert data["is_valid"] is False
    assert data["issues"][0]["error_code"]
    assert data["issues"][0]["severity"]
