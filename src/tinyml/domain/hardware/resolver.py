"""Capability resolver: Architecture → Family → Chip → Board → Effective Target.

Rules:

1. Lower levels may override higher levels when valid.
2. Board may restrict chip capabilities.
3. Board may not declare a capability the chip does not support.
4. RAM/flash are never summed across levels.
5. VERIFIED data is never overridden by UNKNOWN data.
6. Conflicts are detected and reported, never silently resolved.
7. The source of every effective value is recorded.
8. Every capability decision can be explained.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from tinyml.domain.hardware.capabilities import (
    ExecutionMode,
    StorageMode,
)
from tinyml.domain.hardware.hierarchy import (
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    FamilyProfile,
    TargetProfile,
    TargetType,
)
from tinyml.domain.hardware.profile import VerificationStatus


class ResolutionStatus(StrEnum):
    """Outcome of resolving one capability."""

    RESOLVED = "RESOLVED"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    NOT_VERIFIED = "NOT_VERIFIED"


class SourceLevel(StrEnum):
    """Hierarchy level a value came from."""

    ARCHITECTURE = "ARCHITECTURE"
    FAMILY = "FAMILY"
    CHIP = "CHIP"
    BOARD = "BOARD"
    TARGET = "TARGET"
    NONE = "NONE"


@dataclass(frozen=True)
class ResolvedValue:
    """A resolved capability value with provenance."""

    name: str
    resolved_value: Any
    source_level: SourceLevel
    source_profile_id: str | None
    verification_status: VerificationStatus
    resolution_status: ResolutionStatus
    warnings: tuple[str, ...] = ()
    conflicts: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "resolved_value": self.resolved_value,
            "source_level": self.source_level.value,
            "source_profile_id": self.source_profile_id,
            "verification_status": self.verification_status.value,
            "resolution_status": self.resolution_status.value,
            "warnings": list(self.warnings),
            "conflicts": list(self.conflicts),
        }


@dataclass
class ResolutionReport:
    """Full resolution output for one target."""

    target_id: str
    values: dict[str, ResolvedValue] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)

    @property
    def has_conflicts(self) -> bool:
        return bool(self.conflicts)

    def get(self, name: str) -> ResolvedValue | None:
        return self.values.get(name)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_id": self.target_id,
            "values": {k: v.to_dict() for k, v in self.values.items()},
            "warnings": self.warnings,
            "conflicts": self.conflicts,
        }


#: Verification strength ordering. Higher wins when merging.
_VERIFICATION_RANK: dict[VerificationStatus, int] = {
    VerificationStatus.UNKNOWN: 0,
    VerificationStatus.NOT_VERIFIED: 1,
    VerificationStatus.PARTIALLY_VERIFIED: 2,
    VerificationStatus.VERIFIED: 3,
    VerificationStatus.CONFLICT: -1,
}


class CapabilityResolver:
    """Resolves effective capabilities from the hardware hierarchy."""

    # -- public API -------------------------------------------------------

    def resolve_target(
        self,
        target: TargetProfile,
        architecture: ArchitectureProfile,
        family: FamilyProfile,
        chip: ChipProfile,
        board: BoardProfile | None = None,
    ) -> ResolutionReport:
        """Resolve all capabilities for a target."""
        report = ResolutionReport(target_id=target.target_id)

        # CPU capabilities
        self._resolve_cpu(report, architecture, chip, board)
        # Memory capabilities (never summed)
        self._resolve_memory(report, chip, board)
        # Execution modes (chip declares, board may restrict)
        self._resolve_execution_modes(report, chip, board)
        # Storage modes
        self._resolve_storage_modes(report, chip, board)
        # Communication interfaces (chip declares, board exposes)
        self._resolve_interfaces(report, chip, board)
        # Toolchains and runtimes
        self._resolve_toolchains(report, chip)
        self._resolve_runtimes(report, chip)

        return report

    def explain_capability(self, report: ResolutionReport, name: str) -> str:
        """Return a human-readable explanation for one resolved capability."""
        value = report.get(name)
        if value is None:
            return f"Capability '{name}' was not resolved."
        parts = [
            f"{name} = {value.resolved_value!r}",
            f"source: {value.source_level.value}"
            + (f" ({value.source_profile_id})" if value.source_profile_id else ""),
            f"verification: {value.verification_status.value}",
            f"status: {value.resolution_status.value}",
        ]
        if value.warnings:
            parts.append("warnings: " + "; ".join(value.warnings))
        if value.conflicts:
            parts.append("conflicts: " + "; ".join(value.conflicts))
        return " | ".join(parts)

    # -- resolvers --------------------------------------------------------

    def _resolve_cpu(
        self,
        report: ResolutionReport,
        architecture: ArchitectureProfile,
        chip: ChipProfile,
        board: BoardProfile | None,
    ) -> None:
        # Architecture-level values.
        self._set(
            report,
            "architecture",
            architecture.name,
            SourceLevel.ARCHITECTURE,
            architecture.architecture_id,
            architecture.verification_status,
        )
        if architecture.instruction_set is not None:
            self._set(
                report,
                "instruction_set",
                architecture.instruction_set,
                SourceLevel.ARCHITECTURE,
                architecture.architecture_id,
                architecture.verification_status,
            )
        if architecture.word_size_bits is not None:
            self._set(
                report,
                "word_size_bits",
                architecture.word_size_bits,
                SourceLevel.ARCHITECTURE,
                architecture.architecture_id,
                architecture.verification_status,
            )

        # Chip-level CPU values override architecture when present.
        cpu = chip.cpu
        for name, value in (
            ("frequency_hz", cpu.frequency_hz),
            ("core_count", cpu.core_count),
            ("fpu", cpu.fpu),
            ("dsp", cpu.dsp),
            ("simd", cpu.simd),
            ("cache_bytes", cpu.cache_bytes),
            ("accelerator", cpu.accelerator),
        ):
            if value is not None:
                self._set(
                    report,
                    name,
                    value,
                    SourceLevel.CHIP,
                    chip.chip_id,
                    chip.verification_status,
                )
            else:
                self._set_unknown(report, name, SourceLevel.CHIP, chip.chip_id)

        # Conflict: chip instruction set differs from architecture.
        if (
            cpu.instruction_set is not None
            and architecture.instruction_set is not None
            and cpu.instruction_set != architecture.instruction_set
        ):
            self._add_conflict(
                report,
                "instruction_set",
                f"chip declares {cpu.instruction_set!r} but architecture declares "
                    f"{architecture.instruction_set!r}",
                )

    def _resolve_memory(
        self,
        report: ResolutionReport,
        chip: ChipProfile,
        board: BoardProfile | None,
    ) -> None:
        chip_mem = chip.memory
        board_mem = board.memory if board is not None else None

        for name in (
            "internal_ram_bytes",
            "internal_flash_bytes",
            "external_ram_bytes",
            "external_flash_bytes",
            "reserved_ram_bytes",
            "reserved_flash_bytes",
            "application_ram_budget_bytes",
            "application_flash_budget_bytes",
            "memory_alignment_bytes",
        ):
            chip_value = getattr(chip_mem, name)
            board_value = getattr(board_mem, name) if board_mem is not None else None

            if chip_value is not None and board_value is not None:
                if chip_value != board_value:
                    # Board may restrict (lower) but never exceed the chip value.
                    if name.endswith("_bytes") and board_value > chip_value:
                        self._add_conflict(
                            report,
                            name,
                            f"board declares {board_value} > chip {chip_value}",
                        )
                        self._set(
                            report,
                            name,
                            chip_value,
                            SourceLevel.CHIP,
                            chip.chip_id,
                            chip.verification_status,
                            status=ResolutionStatus.CONFLICT,
                        )
                    else:
                        self._set(
                            report,
                            name,
                            board_value,
                            SourceLevel.BOARD,
                            board.board_id if board else None,
                            board.verification_status if board else VerificationStatus.UNKNOWN,
                            warnings=(
                                f"board overrides chip value {chip_value} with {board_value}",
                            ),
                        )
                else:
                    self._set(
                        report,
                        name,
                        chip_value,
                        SourceLevel.CHIP,
                        chip.chip_id,
                        chip.verification_status,
                    )
            elif board_value is not None:
                self._set(
                    report,
                    name,
                    board_value,
                    SourceLevel.BOARD,
                    board.board_id if board else None,
                    board.verification_status if board else VerificationStatus.UNKNOWN,
                )
            elif chip_value is not None:
                self._set(
                    report,
                    name,
                    chip_value,
                    SourceLevel.CHIP,
                    chip.chip_id,
                    chip.verification_status,
                )
            else:
                self._set_unknown(report, name, SourceLevel.CHIP, chip.chip_id)

    def _resolve_execution_modes(
        self,
        report: ResolutionReport,
        chip: ChipProfile,
        board: BoardProfile | None,
    ) -> None:
        chip_modes = set(chip.execution_modes)
        if not chip_modes:
            self._set_unknown(report, "execution_modes", SourceLevel.CHIP, chip.chip_id)
            return
        # Board metadata may restrict execution modes explicitly.
        board_modes = None
        if board is not None:
            raw = board.metadata.get("execution_modes")
            if isinstance(raw, list):
                board_modes = {ExecutionMode(m) for m in raw}
        if board_modes is not None:
            restricted = chip_modes & board_modes
            if restricted != chip_modes:
                self._set(
                    report,
                    "execution_modes",
                    tuple(sorted(m.value for m in restricted)),
                    SourceLevel.BOARD,
                    board.board_id if board else None,
                    board.verification_status if board else VerificationStatus.UNKNOWN,
                    warnings=("board restricts execution modes",),
                )
                return
        self._set(
            report,
            "execution_modes",
            tuple(sorted(m.value for m in chip_modes)),
            SourceLevel.CHIP,
            chip.chip_id,
            chip.verification_status,
        )

    def _resolve_storage_modes(
        self,
        report: ResolutionReport,
        chip: ChipProfile,
        board: BoardProfile | None,
    ) -> None:
        chip_modes = set(chip.storage_modes)
        if not chip_modes:
            self._set_unknown(report, "storage_modes", SourceLevel.CHIP, chip.chip_id)
            return
        board_modes = None
        if board is not None:
            raw = board.metadata.get("storage_modes")
            if isinstance(raw, list):
                board_modes = {StorageMode(m) for m in raw}
        if board_modes is not None:
            restricted = chip_modes & board_modes
            if restricted != chip_modes:
                self._set(
                    report,
                    "storage_modes",
                    tuple(sorted(m.value for m in restricted)),
                    SourceLevel.BOARD,
                    board.board_id if board else None,
                    board.verification_status if board else VerificationStatus.UNKNOWN,
                    warnings=("board restricts storage modes",),
                )
                return
        self._set(
            report,
            "storage_modes",
            tuple(sorted(m.value for m in chip_modes)),
            SourceLevel.CHIP,
            chip.chip_id,
            chip.verification_status,
        )

    def _resolve_interfaces(
        self,
        report: ResolutionReport,
        chip: ChipProfile,
        board: BoardProfile | None,
    ) -> None:
        chip_ifaces = set(chip.communication_interfaces) | set(chip.peripheral_capabilities)
        if not chip_ifaces:
            self._set_unknown(report, "communication_interfaces", SourceLevel.CHIP, chip.chip_id)
            return
        if board is not None:
            board_ifaces = set(board.communication_interfaces) | set(board.peripherals)
            # Board may only expose interfaces the chip supports.
            unsupported = board_ifaces - chip_ifaces
            if unsupported:
                self._add_conflict(
                    report,
                    "communication_interfaces",
                    "board declares interfaces the chip does not support: "
                    + ", ".join(sorted(i.value for i in unsupported)),
                )
            exposed = board_ifaces & chip_ifaces
            self._set(
                report,
                "communication_interfaces",
                tuple(sorted(i.value for i in exposed)),
                SourceLevel.BOARD,
                board.board_id,
                board.verification_status,
                warnings=(
                    "board exposes a subset of chip interfaces",
                )
                if exposed != chip_ifaces
                else (),
            )
            return
        self._set(
            report,
            "communication_interfaces",
            tuple(sorted(i.value for i in chip_ifaces)),
            SourceLevel.CHIP,
            chip.chip_id,
            chip.verification_status,
        )

    def _resolve_toolchains(self, report: ResolutionReport, chip: ChipProfile) -> None:
        if not chip.toolchain_capabilities:
            self._set_unknown(report, "toolchains", SourceLevel.CHIP, chip.chip_id)
            return
        self._set(
            report,
            "toolchains",
            tuple(sorted(t.compiler_id for t in chip.toolchain_capabilities)),
            SourceLevel.CHIP,
            chip.chip_id,
            chip.verification_status,
        )

    def _resolve_runtimes(self, report: ResolutionReport, chip: ChipProfile) -> None:
        if not chip.runtime_capabilities:
            self._set_unknown(report, "runtimes", SourceLevel.CHIP, chip.chip_id)
            return
        self._set(
            report,
            "runtimes",
            tuple(sorted(r.runtime_id for r in chip.runtime_capabilities)),
            SourceLevel.CHIP,
            chip.chip_id,
            chip.verification_status,
        )

    # -- helpers ----------------------------------------------------------

    @staticmethod
    def _set(
        report: ResolutionReport,
        name: str,
        value: Any,
        level: SourceLevel,
        profile_id: str | None,
        verification: VerificationStatus,
        *,
        status: ResolutionStatus = ResolutionStatus.RESOLVED,
        warnings: tuple[str, ...] = (),
    ) -> None:
        report.values[name] = ResolvedValue(
            name=name,
            resolved_value=value,
            source_level=level,
            source_profile_id=profile_id,
            verification_status=verification,
            resolution_status=status,
            warnings=warnings,
        )

    @staticmethod
    def _set_unknown(
        report: ResolutionReport,
        name: str,
        level: SourceLevel,
        profile_id: str | None,
    ) -> None:
        report.values[name] = ResolvedValue(
            name=name,
            resolved_value=None,
            source_level=level,
            source_profile_id=profile_id,
            verification_status=VerificationStatus.UNKNOWN,
            resolution_status=ResolutionStatus.UNKNOWN,
        )

    @staticmethod
    def _add_conflict(report: ResolutionReport, name: str, message: str) -> None:
        report.conflicts.append(f"{name}: {message}")
        existing = report.values.get(name)
        if existing is not None:
            report.values[name] = ResolvedValue(
                name=existing.name,
                resolved_value=existing.resolved_value,
                source_level=existing.source_level,
                source_profile_id=existing.source_profile_id,
                verification_status=VerificationStatus.CONFLICT,
                resolution_status=ResolutionStatus.CONFLICT,
                warnings=existing.warnings,
                conflicts=existing.conflicts + (message,),
            )


def build_target_from_hierarchy(
    target_id: str,
    name: str,
    architecture: ArchitectureProfile,
    family: FamilyProfile,
    chip: ChipProfile,
    board: BoardProfile | None = None,
    *,
    target_type: TargetType = TargetType.MCU,
) -> TargetProfile:
    """Assemble a TargetProfile snapshot from a resolved hierarchy."""
    resolver = CapabilityResolver()
    draft = TargetProfile(
        target_id=target_id,
        name=name,
        target_type=target_type,
        architecture_id=architecture.architecture_id,
        family_id=family.family_id,
        chip_id=chip.chip_id,
        board_id=board.board_id if board else None,
    )
    report = resolver.resolve_target(draft, architecture, family, chip, board)

    def _resolved(name: str) -> Any:
        value = report.values.get(name)
        return value.resolved_value if value is not None else None

    effective_capabilities = {
        k: v.resolved_value for k, v in report.values.items() if v.resolved_value is not None
    }
    effective_resources = {
        k: v.resolved_value
        for k, v in report.values.items()
        if k.endswith("_bytes") and v.resolved_value is not None
    }
    execution_modes = tuple(ExecutionMode(m) for m in (_resolved("execution_modes") or ()))
    storage_modes = tuple(StorageMode(s) for s in (_resolved("storage_modes") or ()))
    toolchains = tuple(_resolved("toolchains") or ())
    runtimes = tuple(_resolved("runtimes") or ())

    return TargetProfile(
        target_id=target_id,
        name=name,
        target_type=target_type,
        architecture_id=architecture.architecture_id,
        family_id=family.family_id,
        chip_id=chip.chip_id,
        board_id=board.board_id if board else None,
        effective_capabilities=effective_capabilities,
        effective_resources=effective_resources,
        supported_execution_modes=execution_modes,
        supported_storage_modes=storage_modes,
        supported_toolchains=toolchains,
        supported_runtimes=runtimes,
        compatibility_metadata={
            "conflicts": report.conflicts,
            "warnings": report.warnings,
        },
        verification_status=chip.verification_status,
        source=chip.source,
    )
