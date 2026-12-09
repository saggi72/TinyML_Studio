"""Target profile manager: CRUD, validation, import/export (ADP-M01)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import HardwareHierarchyError
from tinyml.domain.hardware.hierarchy import (
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    FamilyProfile,
    TargetProfile,
)
from tinyml.domain.hardware.hierarchy_repository import HardwareHierarchyRepository
from tinyml.domain.hardware.validation import TargetProfileValidator, ValidationReport

PROFILE_KINDS = ("architecture", "family", "chip", "board", "target")


class TargetProfileManager:
    """Coordinates hardware hierarchy persistence and validation."""

    def __init__(
        self,
        repository: HardwareHierarchyRepository,
        validator: TargetProfileValidator,
        event_bus: EventBus,
    ) -> None:
        self._repository = repository
        self._validator = validator
        self._event_bus = event_bus

    # -- create / update --------------------------------------------------

    def create_profile(self, profile: Any) -> Any:
        """Persist a new profile of any hierarchy level."""
        kind = self._kind_of(profile)
        self._save(kind, profile)
        self._event_bus.emit(
            EventType.TARGET_PROFILE_CREATED,
            {"kind": kind, "profile_id": self._profile_id(profile)},
            source="target_profile_manager",
        )
        return profile

    def update_profile(self, profile: Any) -> Any:
        kind = self._kind_of(profile)
        self._save(kind, profile)
        self._event_bus.emit(
            EventType.TARGET_PROFILE_UPDATED,
            {"kind": kind, "profile_id": self._profile_id(profile)},
            source="target_profile_manager",
        )
        return profile

    def delete_profile(self, kind: str, profile_id: str) -> None:
        if kind not in PROFILE_KINDS:
            raise HardwareHierarchyError(
                f"Unknown profile kind: {kind}",
                code="HARDWARE_PROFILE_KIND_INVALID",
                context={"allowed": list(PROFILE_KINDS)},
            )
        getattr(self._repository, f"delete_{kind}")(profile_id)
        self._event_bus.emit(
            EventType.TARGET_PROFILE_DELETED,
            {"kind": kind, "profile_id": profile_id},
            source="target_profile_manager",
        )

    # -- read -------------------------------------------------------------

    def get_profile(self, kind: str, profile_id: str) -> Any:
        if kind not in PROFILE_KINDS:
            raise HardwareHierarchyError(
                f"Unknown profile kind: {kind}",
                code="HARDWARE_PROFILE_KIND_INVALID",
            )
        return getattr(self._repository, f"get_{kind}")(profile_id)

    def list_profiles(self, kind: str, **filters: str) -> list[Any]:
        if kind not in PROFILE_KINDS:
            raise HardwareHierarchyError(
                f"Unknown profile kind: {kind}",
                code="HARDWARE_PROFILE_KIND_INVALID",
            )
        method = getattr(self._repository, f"list_{kind}s")
        return method(**filters) if filters else method()

    # -- validation -------------------------------------------------------

    def validate_profile(self, profile: Any) -> ValidationReport:
        """Validate one profile against its references."""
        kind = self._kind_of(profile)
        if kind == "architecture":
            report = self._validator.validate_architecture(profile)
        elif kind == "family":
            architecture = self._try_get("architecture", profile.architecture_id)
            families = {f.family_id: f for f in self._repository.list_families()}
            report = self._validator.validate_family(profile, architecture, families)
        elif kind == "chip":
            architecture = self._try_get("architecture", profile.architecture_id)
            family = self._try_get("family", profile.family_id)
            report = self._validator.validate_chip(profile, architecture, family)
        elif kind == "board":
            chip = self._try_get("chip", profile.chip_id)
            report = self._validator.validate_board(profile, chip)
        else:
            architecture = self._try_get("architecture", profile.architecture_id)
            family = self._try_get("family", profile.family_id)
            chip = self._try_get("chip", profile.chip_id)
            board = self._try_get("board", profile.board_id) if profile.board_id else None
            report = self._validator.validate_target(profile, architecture, family, chip, board)
        self._event_bus.emit(
            EventType.TARGET_PROFILE_VALIDATED,
            {
                "kind": kind,
                "profile_id": self._profile_id(profile),
                "is_valid": report.is_valid,
                "issue_count": len(report.issues),
            },
            source="target_profile_manager",
        )
        return report

    # -- import / export --------------------------------------------------

    def export_profile(self, profile: Any, path: Path) -> None:
        """Write a profile as YAML or JSON based on the file suffix."""
        data = profile.to_dict()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() == ".json":
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        else:
            path.write_text(
                yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8"
            )

    def import_profile(self, kind: str, path: Path) -> Any:
        """Load a profile from YAML/JSON and persist it."""
        if kind not in PROFILE_KINDS:
            raise HardwareHierarchyError(
                f"Unknown profile kind: {kind}",
                code="HARDWARE_PROFILE_KIND_INVALID",
            )
        try:
            text = path.read_text(encoding="utf-8")
            data = json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)
        except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
            raise HardwareHierarchyError(
                f"Cannot read profile file: {path}",
                code="HARDWARE_PROFILE_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc
        if not isinstance(data, dict):
            raise HardwareHierarchyError(
                "Profile file root must be a mapping",
                code="HARDWARE_PROFILE_INVALID",
            )
        profile = self._from_dict(kind, data)
        self._save(kind, profile)
        self._event_bus.emit(
            EventType.TARGET_PROFILE_IMPORTED,
            {"kind": kind, "profile_id": self._profile_id(profile)},
            source="target_profile_manager",
        )
        return profile

    # -- internals --------------------------------------------------------

    @staticmethod
    def _kind_of(profile: Any) -> str:
        mapping = {
            ArchitectureProfile: "architecture",
            FamilyProfile: "family",
            ChipProfile: "chip",
            BoardProfile: "board",
            TargetProfile: "target",
        }
        for cls, kind in mapping.items():
            if isinstance(profile, cls):
                return kind
        raise HardwareHierarchyError(
            f"Unsupported profile type: {type(profile).__name__}",
            code="HARDWARE_PROFILE_KIND_INVALID",
        )

    @staticmethod
    def _profile_id(profile: Any) -> str:
        for attr in ("architecture_id", "family_id", "chip_id", "board_id", "target_id"):
            value = getattr(profile, attr, None)
            if value:
                return value
        return ""

    def _save(self, kind: str, profile: Any) -> None:
        getattr(self._repository, f"save_{kind}")(profile)

    def _try_get(self, kind: str, profile_id: str) -> Any:
        try:
            return getattr(self._repository, f"get_{kind}")(profile_id)
        except HardwareHierarchyError:
            return None

    @staticmethod
    def _from_dict(kind: str, data: dict[str, Any]) -> Any:
        mapping = {
            "architecture": ArchitectureProfile,
            "family": FamilyProfile,
            "chip": ChipProfile,
            "board": BoardProfile,
            "target": TargetProfile,
        }
        return mapping[kind].from_dict(data)
