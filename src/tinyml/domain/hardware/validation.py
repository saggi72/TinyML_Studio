"""Structured validation for hardware hierarchy profiles."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from tinyml.domain.hardware.hierarchy import (
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    FamilyProfile,
    TargetProfile,
)


class Severity(StrEnum):
    CRITICAL = "CRITICAL"
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass(frozen=True)
class ValidationIssue:
    """One structured validation problem."""

    error_code: str
    severity: Severity
    field_path: str
    message: str
    context: dict[str, Any] = field(default_factory=dict)
    suggested_resolution: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "error_code": self.error_code,
            "severity": self.severity.value,
            "field_path": self.field_path,
            "message": self.message,
            "context": self.context,
            "suggested_resolution": self.suggested_resolution,
        }


@dataclass
class ValidationReport:
    """Collected validation issues."""

    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not any(i.severity in (Severity.CRITICAL, Severity.ERROR) for i in self.issues)

    @property
    def has_critical(self) -> bool:
        return any(i.severity == Severity.CRITICAL for i in self.issues)

    def add(self, issue: ValidationIssue) -> None:
        self.issues.append(issue)

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "issues": [i.to_dict() for i in self.issues],
        }


class TargetProfileValidator:
    """Validates hierarchy profiles, relationships, capabilities and evidence."""

    # -- individual profiles ----------------------------------------------

    def validate_architecture(self, profile: ArchitectureProfile) -> ValidationReport:
        report = ValidationReport()
        if profile.verification_status.value == "VERIFIED" and not profile.evidence.entries:
            report.add(
                ValidationIssue(
                    error_code="EVIDENCE_MISSING",
                    severity=Severity.WARNING,
                    field_path="evidence",
                    message="Architecture is marked VERIFIED but has no evidence",
                    suggested_resolution="Attach datasheet or reference manual evidence",
                )
            )
        return report

    def validate_family(
        self,
        profile: FamilyProfile,
        architecture: ArchitectureProfile | None,
        known_families: dict[str, FamilyProfile] | None = None,
    ) -> ValidationReport:
        report = ValidationReport()
        if architecture is None:
            report.add(
                ValidationIssue(
                    error_code="MISSING_ARCHITECTURE",
                    severity=Severity.ERROR,
                    field_path="architecture_id",
                    message=f"Family references unknown architecture: {profile.architecture_id}",
                    suggested_resolution="Create the architecture profile first",
                )
            )
        if profile.parent_family_id is not None:
            known = known_families or {}
            if profile.parent_family_id not in known:
                report.add(
                    ValidationIssue(
                        error_code="MISSING_PARENT_FAMILY",
                        severity=Severity.ERROR,
                        field_path="parent_family_id",
                        message=f"Parent family not found: {profile.parent_family_id}",
                    )
                )
            else:
                self._check_family_cycle(profile, known, report)
        return report

    def validate_chip(
        self,
        profile: ChipProfile,
        architecture: ArchitectureProfile | None,
        family: FamilyProfile | None,
    ) -> ValidationReport:
        report = ValidationReport()
        if architecture is None:
            report.add(
                ValidationIssue(
                    error_code="MISSING_ARCHITECTURE",
                    severity=Severity.ERROR,
                    field_path="architecture_id",
                    message=f"Chip references unknown architecture: {profile.architecture_id}",
                )
            )
        if family is None:
            report.add(
                ValidationIssue(
                    error_code="MISSING_FAMILY",
                    severity=Severity.ERROR,
                    field_path="family_id",
                    message=f"Chip references unknown family: {profile.family_id}",
                )
            )
        elif family.architecture_id != profile.architecture_id:
            report.add(
                ValidationIssue(
                    error_code="CHIP_FAMILY_ARCHITECTURE_MISMATCH",
                    severity=Severity.ERROR,
                    field_path="architecture_id",
                    message=(
                        f"Chip architecture {profile.architecture_id} does not match family "
                        f"architecture {family.architecture_id}"
                    ),
                    suggested_resolution="Align chip and family architecture ids",
                )
            )
        # Numeric sanity (constructors already reject negatives; this catches ranges).
        if profile.cpu.frequency_hz is not None and profile.cpu.frequency_hz > 10_000_000_000:
            report.add(
                ValidationIssue(
                    error_code="FREQUENCY_OUT_OF_RANGE",
                    severity=Severity.WARNING,
                    field_path="cpu.frequency_hz",
                    message="Frequency exceeds 10 GHz; verify the unit is Hz",
                )
            )
        if profile.verification_status.value == "VERIFIED" and not profile.evidence.entries:
            report.add(
                ValidationIssue(
                    error_code="EVIDENCE_MISSING",
                    severity=Severity.WARNING,
                    field_path="evidence",
                    message="Chip is marked VERIFIED but has no evidence",
                )
            )
        return report

    def validate_board(
        self,
        profile: BoardProfile,
        chip: ChipProfile | None,
    ) -> ValidationReport:
        report = ValidationReport()
        if chip is None:
            report.add(
                ValidationIssue(
                    error_code="MISSING_CHIP",
                    severity=Severity.ERROR,
                    field_path="chip_id",
                    message=f"Board references unknown chip: {profile.chip_id}",
                )
            )
            return report

        chip_ifaces = set(chip.communication_interfaces) | set(chip.peripheral_capabilities)
        board_ifaces = set(profile.communication_interfaces) | set(profile.peripherals)
        unsupported = board_ifaces - chip_ifaces
        if unsupported:
            report.add(
                ValidationIssue(
                    error_code="BOARD_UNSUPPORTED_INTERFACE",
                    severity=Severity.ERROR,
                    field_path="communication_interfaces",
                    message=(
                        "Board declares interfaces the chip does not support: "
                        + ", ".join(sorted(i.value for i in unsupported))
                    ),
                    suggested_resolution="Remove the interface or correct the chip profile",
                )
            )

        # Board memory must not exceed chip memory.
        for name in ("internal_ram_bytes", "internal_flash_bytes"):
            chip_value = getattr(chip.memory, name)
            board_value = getattr(profile.memory, name)
            if chip_value is not None and board_value is not None and board_value > chip_value:
                report.add(
                    ValidationIssue(
                        error_code="BOARD_MEMORY_EXCEEDS_CHIP",
                        severity=Severity.ERROR,
                        field_path=f"memory.{name}",
                        message=f"Board {name} {board_value} exceeds chip {chip_value}",
                        suggested_resolution="Correct the board or chip memory value",
                    )
                )
        return report

    def validate_target(
        self,
        profile: TargetProfile,
        architecture: ArchitectureProfile | None,
        family: FamilyProfile | None,
        chip: ChipProfile | None,
        board: BoardProfile | None,
    ) -> ValidationReport:
        report = ValidationReport()
        for name, value in (
            ("architecture_id", architecture),
            ("family_id", family),
            ("chip_id", chip),
        ):
            if value is None:
                report.add(
                    ValidationIssue(
                        error_code="MISSING_REFERENCE",
                        severity=Severity.ERROR,
                        field_path=name,
                        message=f"Target references unknown {name}",
                    )
                )
        if profile.board_id is not None and board is None:
            report.add(
                ValidationIssue(
                    error_code="MISSING_BOARD",
                    severity=Severity.ERROR,
                    field_path="board_id",
                    message=f"Target references unknown board: {profile.board_id}",
                )
            )
        if board is not None and chip is not None and board.chip_id != chip.chip_id:
            report.add(
                ValidationIssue(
                    error_code="BOARD_CHIP_MISMATCH",
                    severity=Severity.ERROR,
                    field_path="board_id",
                    message=f"Board {board.board_id} does not belong to chip {chip.chip_id}",
                )
            )
        if profile.schema_version < 1:
            report.add(
                ValidationIssue(
                    error_code="INVALID_SCHEMA_VERSION",
                    severity=Severity.CRITICAL,
                    field_path="schema_version",
                    message="Schema version must be >= 1",
                )
            )
        return report

    # -- helpers ----------------------------------------------------------

    @staticmethod
    def _check_family_cycle(
        profile: FamilyProfile,
        known: dict[str, FamilyProfile],
        report: ValidationReport,
    ) -> None:
        seen = {profile.family_id}
        current = profile.parent_family_id
        while current is not None:
            if current in seen:
                report.add(
                    ValidationIssue(
                        error_code="INHERITANCE_CYCLE",
                        severity=Severity.CRITICAL,
                        field_path="parent_family_id",
                        message=f"Family inheritance cycle detected at {current}",
                        suggested_resolution="Break the parent chain",
                    )
                )
                return
            seen.add(current)
            parent = known.get(current)
            current = parent.parent_family_id if parent is not None else None
