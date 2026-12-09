"""Unit tests for the capability resolver (ADP-M01)."""

from __future__ import annotations

from tinyml.domain.hardware import (
    ArchitectureProfile,
    BoardProfile,
    CapabilityResolver,
    ChipProfile,
    CommunicationInterface,
    CpuCapabilities,
    ExecutionMode,
    FamilyProfile,
    MemoryCapabilities,
    ResolutionStatus,
    SourceLevel,
    StorageMode,
    TargetProfile,
    TargetType,
    VerificationStatus,
    build_target_from_hierarchy,
)


def _hierarchy(
    *,
    chip_cpu: CpuCapabilities | None = None,
    chip_memory: MemoryCapabilities | None = None,
    board_memory: MemoryCapabilities | None = None,
    board_interfaces: tuple[CommunicationInterface, ...] = (),
    chip_interfaces: tuple[CommunicationInterface, ...] = (CommunicationInterface.UART,),
    chip_modes: tuple[ExecutionMode, ...] = (ExecutionMode.BARE_METAL,),
    board_metadata: dict | None = None,
):
    architecture = ArchitectureProfile(
        architecture_id="arm-cortex-m4",
        name="ARM Cortex-M4",
        instruction_set="ARMv7E-M",
        word_size_bits=32,
        verification_status=VerificationStatus.VERIFIED,
    )
    family = FamilyProfile(
        family_id="stm32f4",
        name="STM32F4",
        architecture_id="arm-cortex-m4",
    )
    chip = ChipProfile(
        chip_id="stm32f407vg",
        manufacturer="STMicroelectronics",
        family_id="stm32f4",
        architecture_id="arm-cortex-m4",
        part_number="STM32F407VGT6",
        cpu=chip_cpu or CpuCapabilities(),
        memory=chip_memory or MemoryCapabilities(),
        communication_interfaces=chip_interfaces,
        execution_modes=chip_modes,
        storage_modes=(StorageMode.EMBEDDED_MODEL,),
        verification_status=VerificationStatus.PARTIALLY_VERIFIED,
    )
    board = None
    if board_memory is not None or board_interfaces or board_metadata is not None:
        board = BoardProfile(
            board_id="stm32f407-discovery",
            manufacturer="STMicroelectronics",
            name="STM32F407 Discovery",
            chip_id="stm32f407vg",
            memory=board_memory or MemoryCapabilities(),
            communication_interfaces=board_interfaces,
            metadata=board_metadata or {},
        )
    return architecture, family, chip, board


def _target(board: BoardProfile | None = None) -> TargetProfile:
    return TargetProfile(
        target_id="t1",
        name="Target",
        target_type=TargetType.MCU,
        architecture_id="arm-cortex-m4",
        family_id="stm32f4",
        chip_id="stm32f407vg",
        board_id=board.board_id if board else None,
    )


def test_resolves_architecture_values() -> None:
    architecture, family, chip, board = _hierarchy()
    report = CapabilityResolver().resolve_target(_target(board), architecture, family, chip, board)

    assert report.get("architecture").resolved_value == "ARM Cortex-M4"
    assert report.get("architecture").source_level == SourceLevel.ARCHITECTURE
    assert report.get("instruction_set").resolved_value == "ARMv7E-M"


def test_chip_values_override_architecture() -> None:
    architecture, family, chip, board = _hierarchy(
        chip_cpu=CpuCapabilities(frequency_hz=168_000_000, fpu=True)
    )
    report = CapabilityResolver().resolve_target(_target(board), architecture, family, chip, board)

    assert report.get("frequency_hz").resolved_value == 168_000_000
    assert report.get("frequency_hz").source_level == SourceLevel.CHIP
    assert report.get("fpu").resolved_value is True


def test_unknown_values_are_reported_unknown() -> None:
    architecture, family, chip, board = _hierarchy()
    report = CapabilityResolver().resolve_target(_target(board), architecture, family, chip, board)

    assert report.get("frequency_hz").resolution_status == ResolutionStatus.UNKNOWN
    assert report.get("frequency_hz").resolved_value is None


def test_memory_is_never_summed() -> None:
    architecture, family, chip, board = _hierarchy(
        chip_memory=MemoryCapabilities(internal_ram_bytes=196_608),
        board_memory=MemoryCapabilities(internal_ram_bytes=131_072),
    )
    report = CapabilityResolver().resolve_target(_target(board), architecture, family, chip, board)

    # Board restricts the chip value; it is not added to it.
    assert report.get("internal_ram_bytes").resolved_value == 131_072
    assert report.get("internal_ram_bytes").source_level == SourceLevel.BOARD


def test_board_memory_exceeding_chip_is_conflict() -> None:
    architecture, family, chip, board = _hierarchy(
        chip_memory=MemoryCapabilities(internal_ram_bytes=196_608),
        board_memory=MemoryCapabilities(internal_ram_bytes=262_144),
    )
    report = CapabilityResolver().resolve_target(_target(board), architecture, family, chip, board)

    assert report.has_conflicts
    assert report.get("internal_ram_bytes").resolution_status == ResolutionStatus.CONFLICT
    assert report.get("internal_ram_bytes").resolved_value == 196_608


def test_board_restricts_execution_modes() -> None:
    architecture, family, chip, board = _hierarchy(
        chip_modes=(ExecutionMode.BARE_METAL, ExecutionMode.FREERTOS),
        board_metadata={"execution_modes": ["BARE_METAL"]},
    )
    report = CapabilityResolver().resolve_target(_target(board), architecture, family, chip, board)

    assert report.get("execution_modes").resolved_value == ("BARE_METAL",)
    assert report.get("execution_modes").source_level == SourceLevel.BOARD


def test_board_interface_not_supported_by_chip_is_conflict() -> None:
    architecture, family, chip, board = _hierarchy(
        chip_interfaces=(CommunicationInterface.UART,),
        board_interfaces=(CommunicationInterface.UART, CommunicationInterface.ETHERNET),
    )
    report = CapabilityResolver().resolve_target(_target(board), architecture, family, chip, board)

    assert report.has_conflicts
    assert any("ETHERNET" in c for c in report.conflicts)


def test_board_exposes_subset_of_chip_interfaces() -> None:
    architecture, family, chip, board = _hierarchy(
        chip_interfaces=(CommunicationInterface.UART, CommunicationInterface.CAN),
        board_interfaces=(CommunicationInterface.UART,),
    )
    report = CapabilityResolver().resolve_target(_target(board), architecture, family, chip, board)

    assert report.get("communication_interfaces").resolved_value == ("UART",)
    assert not report.has_conflicts


def test_explain_capability() -> None:
    architecture, family, chip, board = _hierarchy(
        chip_cpu=CpuCapabilities(frequency_hz=168_000_000)
    )
    resolver = CapabilityResolver()
    report = resolver.resolve_target(_target(board), architecture, family, chip, board)

    explanation = resolver.explain_capability(report, "frequency_hz")

    assert "frequency_hz" in explanation
    assert "CHIP" in explanation
    assert "RESOLVED" in explanation


def test_build_target_from_hierarchy() -> None:
    architecture, family, chip, board = _hierarchy(
        chip_cpu=CpuCapabilities(frequency_hz=168_000_000, fpu=True),
        chip_memory=MemoryCapabilities(internal_ram_bytes=196_608),
    )

    target = build_target_from_hierarchy("t1", "Target", architecture, family, chip, board)

    assert target.target_id == "t1"
    assert target.effective_capabilities["frequency_hz"] == 168_000_000
    assert target.effective_resources["internal_ram_bytes"] == 196_608
    assert target.supported_execution_modes == (ExecutionMode.BARE_METAL,)
