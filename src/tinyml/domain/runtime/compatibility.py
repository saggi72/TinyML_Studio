"""Compatibility request, per-check results and aggregated report.

Aggregation rules (implemented in :func:`aggregate_status`):

1. Any required check ``UNSUPPORTED`` → overall ``UNSUPPORTED``.
2. No ``UNSUPPORTED`` but any required check ``UNKNOWN`` → overall ``UNKNOWN``.
3. No ``UNSUPPORTED``/``UNKNOWN`` but any required check ``NOT_VERIFIED`` → overall
   ``NOT_VERIFIED``.
4. All required checks ``SUPPORTED`` → overall ``SUPPORTED``.
5. ``DEPENDENCY_MISSING`` / ``NOT_IMPLEMENTED`` on a required check behave like
   ``UNSUPPORTED`` for aggregation but keep their own status in the check list.

Unknown is never upgraded to supported; not verified is never upgraded to compatible.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from tinyml.domain.runtime.status import (
    REQUIRED_CHECKS,
    CheckId,
    CompatibilityStatus,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class CompatibilityRequest:
    """Inputs for one compatibility evaluation."""

    artifact: Any  # ModelArtifactVersionRef
    target_profile_id: str
    runtime_id: str
    deployment_contract_id: str | None = None
    runtime_config: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("target_profile_id", "runtime_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"CompatibilityRequest requires a non-empty {name}")


@dataclass(frozen=True)
class CompatibilityCheckResult:
    """Outcome of one compatibility check."""

    check_id: CheckId
    status: CompatibilityStatus
    reason: str = ""
    evidence: tuple[str, ...] = ()
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "check_id": self.check_id.value,
            "status": self.status.value,
            "reason": self.reason,
            "evidence": list(self.evidence),
            "details": self.details,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CompatibilityCheckResult:
        return cls(
            check_id=CheckId(data["check_id"]),
            status=CompatibilityStatus(data["status"]),
            reason=data.get("reason", ""),
            evidence=tuple(data.get("evidence", [])),
            details=data.get("details", {}),
        )


#: Precedence order for aggregation: highest wins.
#: UNSUPPORTED > NOT_IMPLEMENTED > DEPENDENCY_MISSING > UNKNOWN > NOT_VERIFIED > SUPPORTED
AGGREGATION_PRECEDENCE: tuple[CompatibilityStatus, ...] = (
    CompatibilityStatus.UNSUPPORTED,
    CompatibilityStatus.NOT_IMPLEMENTED,
    CompatibilityStatus.DEPENDENCY_MISSING,
    CompatibilityStatus.UNKNOWN,
    CompatibilityStatus.NOT_VERIFIED,
    CompatibilityStatus.SUPPORTED,
)


def aggregate_status(checks: tuple[CompatibilityCheckResult, ...]) -> CompatibilityStatus:
    """Aggregate per-check statuses into an overall verdict.

    The overall status is the highest-precedence status present among the *required*
    checks. This keeps three different situations distinct:

    - ``UNSUPPORTED`` — the runtime cannot do it.
    - ``NOT_IMPLEMENTED`` — TinyML Studio has not built that feature yet.
    - ``DEPENDENCY_MISSING`` — the tool is not installed on this PC.

    The installation check is informational and never participates in aggregation.
    """
    required = {c.check_id: c.status for c in checks if c.check_id in REQUIRED_CHECKS}
    if not required:
        return CompatibilityStatus.UNKNOWN
    for status in AGGREGATION_PRECEDENCE:
        if status in required.values():
            return status
    return CompatibilityStatus.UNKNOWN


@dataclass
class CompatibilityReport:
    """Immutable-once-stored compatibility report."""

    request: CompatibilityRequest
    runtime_descriptor_version: int
    checks: tuple[CompatibilityCheckResult, ...]
    overall_status: CompatibilityStatus
    report_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    target_profile_hash: str = ""
    generator_version: str = "adp-m03.1"
    created_at: datetime = field(default_factory=_utc_now)

    def content_hash(self) -> str:
        """Deterministic hash of the report content (timestamp excluded)."""
        payload = {
            "artifact_version_id": getattr(self.request.artifact, "version_id", ""),
            "artifact_checksum": getattr(self.request.artifact, "artifact_checksum", ""),
            "target_profile_id": self.request.target_profile_id,
            "target_profile_hash": self.target_profile_hash,
            "runtime_id": self.request.runtime_id,
            "runtime_descriptor_version": self.runtime_descriptor_version,
            "runtime_config": self.request.runtime_config,
            "checks": [c.to_dict() for c in self.checks],
            "overall_status": self.overall_status.value,
            "generator_version": self.generator_version,
        }
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        artifact = self.request.artifact
        return {
            "report_id": self.report_id,
            "model_id": getattr(artifact, "model_id", ""),
            "model_version": getattr(artifact, "version", 1),
            "artifact_format": getattr(artifact, "artifact_format", "unknown"),
            "artifact_version_id": getattr(artifact, "version_id", ""),
            "artifact_checksum": getattr(artifact, "artifact_checksum", ""),
            "target_profile_id": self.request.target_profile_id,
            "target_profile_hash": self.target_profile_hash,
            "runtime_id": self.request.runtime_id,
            "runtime_descriptor_version": self.runtime_descriptor_version,
            "deployment_contract_id": self.request.deployment_contract_id,
            "runtime_config": self.request.runtime_config,
            "checks": [c.to_dict() for c in self.checks],
            "overall_status": self.overall_status.value,
            "generator_version": self.generator_version,
            "content_hash": self.content_hash(),
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CompatibilityReport:
        from tinyml.domain.runtime.adapter import ModelArtifactVersionRef

        request = CompatibilityRequest(
            artifact=ModelArtifactVersionRef(
                model_id=data.get("model_id", ""),
                version=int(data.get("model_version", 1)),
                version_id=data["artifact_version_id"],
                artifact_format=data.get("artifact_format", "unknown"),
                artifact_checksum=data["artifact_checksum"],
            ),
            target_profile_id=data["target_profile_id"],
            runtime_id=data["runtime_id"],
            deployment_contract_id=data.get("deployment_contract_id"),
            runtime_config=data.get("runtime_config", {}),
        )
        return cls(
            report_id=data["report_id"],
            request=request,
            runtime_descriptor_version=int(data["runtime_descriptor_version"]),
            checks=tuple(
                CompatibilityCheckResult.from_dict(c) for c in data.get("checks", [])
            ),
            overall_status=CompatibilityStatus(data["overall_status"]),
            target_profile_hash=data.get("target_profile_hash", ""),
            generator_version=data.get("generator_version", "adp-m03.1"),
            created_at=datetime.fromisoformat(data["created_at"]),
        )
