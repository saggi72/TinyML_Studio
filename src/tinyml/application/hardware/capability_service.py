"""Capability query service (ADP-M01)."""

from __future__ import annotations

from typing import Any

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.domain.hardware.capabilities import ExecutionMode, StorageMode
from tinyml.domain.hardware.hierarchy import TargetProfile
from tinyml.domain.hardware.resolver import (
    CapabilityResolver,
    ResolutionReport,
    ResolutionStatus,
)


class CapabilityService:
    """Answers capability questions for resolved targets.

    Every answer is capability-based; no chip-name logic exists here.
    """

    def __init__(self, resolver: CapabilityResolver, event_bus: EventBus) -> None:
        self._resolver = resolver
        self._event_bus = event_bus

    def get_capabilities(self, report: ResolutionReport) -> dict[str, Any]:
        """Return the resolved capability values of a report."""
        return {k: v.resolved_value for k, v in report.values.items()}

    def check_execution_mode(self, report: ResolutionReport, mode: ExecutionMode) -> bool:
        value = report.get("execution_modes")
        if value is None or value.resolution_status != ResolutionStatus.RESOLVED:
            return False
        return mode.value in (value.resolved_value or ())

    def check_storage_mode(self, report: ResolutionReport, mode: StorageMode) -> bool:
        value = report.get("storage_modes")
        if value is None or value.resolution_status != ResolutionStatus.RESOLVED:
            return False
        return mode.value in (value.resolved_value or ())

    def check_toolchain_support(self, report: ResolutionReport, compiler_id: str) -> bool:
        value = report.get("toolchains")
        if value is None or value.resolution_status != ResolutionStatus.RESOLVED:
            return False
        return compiler_id in (value.resolved_value or ())

    def check_runtime_metadata(self, report: ResolutionReport, runtime_id: str) -> bool:
        """Return ``True`` only when the runtime is declared by the chip profile."""
        value = report.get("runtimes")
        if value is None or value.resolution_status != ResolutionStatus.RESOLVED:
            return False
        return runtime_id in (value.resolved_value or ())

    def compare_targets(
        self, left: ResolutionReport, right: ResolutionReport
    ) -> dict[str, Any]:
        """Compare two resolved targets capability by capability."""
        differences: dict[str, Any] = {}
        names = set(left.values) | set(right.values)
        for name in sorted(names):
            left_value = left.values.get(name)
            right_value = right.values.get(name)
            left_resolved = left_value.resolved_value if left_value else None
            right_resolved = right_value.resolved_value if right_value else None
            if left_resolved != right_resolved:
                differences[name] = {
                    "left": left_resolved,
                    "right": right_resolved,
                }
        return differences

    def resolve_and_emit(self, target: TargetProfile, report: ResolutionReport) -> None:
        """Publish a capability resolution event."""
        self._event_bus.emit(
            EventType.TARGET_CAPABILITY_RESOLVED,
            {
                "target_id": target.target_id,
                "conflicts": report.conflicts,
                "resolved_count": len(report.values),
            },
            source="capability_service",
        )
