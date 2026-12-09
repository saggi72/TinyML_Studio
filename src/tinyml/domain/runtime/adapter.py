"""Runtime adapter port and typed request/result objects.

The port lives in the domain layer. Concrete adapters live in the adapters layer.
``convert`` and ``integration_code_spec`` exist only as interface methods and return an
explicit NOT_IMPLEMENTED result — never an exception-as-control-flow and never fake output.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tinyml.domain.model_artifact.inspector import InspectionResult
from tinyml.domain.runtime.descriptor import RuntimeConfigSchema, RuntimeDescriptor
from tinyml.domain.runtime.status import CompatibilityStatus, RuntimeInstallationStatus


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class DetectionContext:
    """Inputs for installation detection."""

    configured_paths: dict[str, str] = field(default_factory=dict)
    timeout_seconds: float = 10.0


@dataclass(frozen=True)
class RuntimeInstallationRecord:
    """Result of one installation detection run."""

    runtime_id: str
    status: RuntimeInstallationStatus
    detected_version: str | None = None
    path: str | None = None
    method: str = ""
    timestamp: datetime = field(default_factory=_utc_now)
    evidence: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "runtime_id": self.runtime_id,
            "status": self.status.value,
            "detected_version": self.detected_version,
            "path": self.path,
            "method": self.method,
            "timestamp": self.timestamp.isoformat(),
            "evidence": self.evidence,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RuntimeInstallationRecord:
        return cls(
            runtime_id=data["runtime_id"],
            status=RuntimeInstallationStatus(data["status"]),
            detected_version=data.get("detected_version"),
            path=data.get("path"),
            method=data.get("method", ""),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            evidence=data.get("evidence", ""),
        )


@dataclass(frozen=True)
class ModelArtifactVersionRef:
    """Reference to one immutable model artifact version (ADP-M02)."""

    model_id: str
    version: int
    version_id: str
    artifact_format: str
    artifact_checksum: str
    artifact_path: Path | None = None

    def __post_init__(self) -> None:
        for name in ("model_id", "version_id", "artifact_format", "artifact_checksum"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"ModelArtifactVersionRef requires a non-empty {name}")
        if self.version < 1:
            raise ValueError("ModelArtifactVersionRef version must be >= 1")


@dataclass(frozen=True)
class ConversionRequest:
    """Input for :meth:`RuntimeAdapter.convert` (NOT_IMPLEMENTED in ADP-M03)."""

    artifact: ModelArtifactVersionRef
    target_id: str | None = None
    options: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ConversionResult:
    """Output of a conversion attempt."""

    status: CompatibilityStatus
    message: str = ""
    output_path: str | None = None


@dataclass(frozen=True)
class IntegrationRequest:
    """Input for :meth:`RuntimeAdapter.integration_code_spec` (NOT_IMPLEMENTED in ADP-M03)."""

    artifact: ModelArtifactVersionRef
    target_id: str | None = None
    language: str | None = None


@dataclass(frozen=True)
class IntegrationSpec:
    """Output of an integration code spec request."""

    status: CompatibilityStatus
    message: str = ""
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class ResourceEstimate:
    """Resource estimate. ADP-M03 never returns MEASURED or STATIC_ANALYSIS."""

    status: CompatibilityStatus
    ram_bytes: int | None = None
    flash_bytes: int | None = None
    method: str = "NOT_IMPLEMENTED"
    notes: str = ""

    def __post_init__(self) -> None:
        if self.method in ("MEASURED", "STATIC_ANALYSIS"):
            raise ValueError(
                "ADP-M03 resource estimates must not claim MEASURED or STATIC_ANALYSIS"
            )


class RuntimeAdapter(ABC):
    """Port every runtime adapter implements."""

    @abstractmethod
    def descriptor(self) -> RuntimeDescriptor: ...

    @abstractmethod
    def detect_installation(self, ctx: DetectionContext) -> RuntimeInstallationRecord: ...

    @abstractmethod
    def inspect_model(self, artifact: ModelArtifactVersionRef) -> InspectionResult:
        """Delegate to the ADP-M02 inspector framework; never a second inspector system."""

    @abstractmethod
    def evaluate_compatibility(self, request: Any) -> Any:
        """Return a CompatibilityReport for the request."""

    @abstractmethod
    def estimate_resources(self, request: Any) -> ResourceEstimate: ...

    @abstractmethod
    def runtime_config_schema(self) -> RuntimeConfigSchema: ...

    @abstractmethod
    def convert(self, request: ConversionRequest) -> ConversionResult:
        """NOT_IMPLEMENTED in ADP-M03."""

    @abstractmethod
    def integration_code_spec(self, request: IntegrationRequest) -> IntegrationSpec:
        """NOT_IMPLEMENTED in ADP-M03."""
