"""Runtime descriptor: declarative, versioned capability manifest.

Every claim carries a ``source`` and a ``verification_state``. Operator lists are never
fabricated: when no authoritative list can be cited the table stays empty and coverage is
``UNKNOWN``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import RuntimeErrorBase
from tinyml.domain.hardware.profile import VerificationStatus

DESCRIPTOR_SCHEMA_VERSION = 1


class ExecutionModel(StrEnum):
    """Execution model a runtime supports."""

    BARE_METAL = "BARE_METAL"
    FREERTOS = "FREERTOS"


class ModelStorageMode(StrEnum):
    """How a runtime can store a model on the target."""

    EMBEDDED_MODEL = "EMBEDDED_MODEL"
    EXTERNAL_MODEL = "EXTERNAL_MODEL"


class OutputLanguage(StrEnum):
    """Source language a runtime can integrate with."""

    C99 = "C99"
    C11 = "C11"
    CPP17 = "CPP17"


class CpuFeature(StrEnum):
    """CPU feature requirements (capability-based, never chip names)."""

    FPU = "FPU"
    DSP = "DSP"
    SIMD = "SIMD"


@dataclass(frozen=True)
class SourceRef:
    """Provenance of a descriptor claim."""

    source_type: str
    source_name: str
    source_url: str | None = None
    document_version: str | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.source_type, str) or not self.source_type.strip():
            raise RuntimeErrorBase(
                "SourceRef requires a non-empty source_type",
                code="RUNTIME_DESCRIPTOR_INVALID",
            )
        if not isinstance(self.source_name, str) or not self.source_name.strip():
            raise RuntimeErrorBase(
                "SourceRef requires a non-empty source_name",
                code="RUNTIME_DESCRIPTOR_INVALID",
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_type": self.source_type,
            "source_name": self.source_name,
            "source_url": self.source_url,
            "document_version": self.document_version,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SourceRef:
        return cls(
            source_type=data["source_type"],
            source_name=data["source_name"],
            source_url=data.get("source_url"),
            document_version=data.get("document_version"),
            notes=data.get("notes", ""),
        )


@dataclass(frozen=True)
class OperatorSupport:
    """Support declaration for one operator."""

    operator_name: str
    supported: bool | None = None
    constraints: str = ""
    source: SourceRef | None = None
    verification_state: VerificationStatus = VerificationStatus.UNKNOWN

    def __post_init__(self) -> None:
        if not isinstance(self.operator_name, str) or not self.operator_name.strip():
            raise RuntimeErrorBase(
                "OperatorSupport requires a non-empty operator_name",
                code="RUNTIME_DESCRIPTOR_INVALID",
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "operator_name": self.operator_name,
            "supported": self.supported,
            "constraints": self.constraints,
            "source": self.source.to_dict() if self.source else None,
            "verification_state": self.verification_state.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OperatorSupport:
        source = data.get("source")
        return cls(
            operator_name=data["operator_name"],
            supported=data.get("supported"),
            constraints=data.get("constraints", ""),
            source=SourceRef.from_dict(source) if source else None,
            verification_state=VerificationStatus(
                data.get("verification_state", VerificationStatus.UNKNOWN.value)
            ),
        )


@dataclass(frozen=True)
class RuntimeConfigSchema:
    """Declared configuration keys a runtime accepts."""

    keys: tuple[str, ...] = ()
    required_keys: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {"keys": list(self.keys), "required_keys": list(self.required_keys)}

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> RuntimeConfigSchema:
        data = data or {}
        return cls(
            keys=tuple(data.get("keys", [])),
            required_keys=tuple(data.get("required_keys", [])),
        )


#: Top-level keys allowed in a descriptor document. Unknown keys are rejected.
ALLOWED_DESCRIPTOR_KEYS: frozenset[str] = frozenset(
    {
        "descriptor_schema_version",
        "runtime_id",
        "display_name",
        "runtime_version_range",
        "supported_model_formats",
        "supported_dtypes",
        "supported_quantization",
        "operators",
        "operator_coverage",
        "supported_architectures",
        "required_cpu_features",
        "execution_models",
        "model_storage_modes",
        "output_languages",
        "required_toolchain_capabilities",
        "python_packages",
        "external_tools",
        "licensing_notes",
        "source",
        "verification_state",
        "config_schema",
    }
)


@dataclass
class RuntimeDescriptor:
    """Declarative capability manifest for one runtime."""

    runtime_id: str
    display_name: str
    descriptor_schema_version: int = DESCRIPTOR_SCHEMA_VERSION
    runtime_version_range: str = ""
    supported_model_formats: tuple[str, ...] = ()
    supported_dtypes: tuple[str, ...] = ()
    supported_quantization: tuple[str, ...] = ()
    operators: tuple[OperatorSupport, ...] = ()
    operator_coverage: VerificationStatus = VerificationStatus.UNKNOWN
    supported_architectures: tuple[str, ...] = ()
    required_cpu_features: tuple[CpuFeature, ...] = ()
    execution_models: tuple[ExecutionModel, ...] = ()
    model_storage_modes: tuple[ModelStorageMode, ...] = ()
    output_languages: tuple[OutputLanguage, ...] = ()
    required_toolchain_capabilities: tuple[str, ...] = ()
    python_packages: tuple[str, ...] = ()
    external_tools: tuple[str, ...] = ()
    licensing_notes: str = ""
    source: SourceRef | None = None
    verification_state: VerificationStatus = VerificationStatus.UNKNOWN
    config_schema: RuntimeConfigSchema = field(default_factory=RuntimeConfigSchema)

    def __post_init__(self) -> None:
        if not isinstance(self.runtime_id, str) or not self.runtime_id.strip():
            raise RuntimeErrorBase(
                "RuntimeDescriptor requires a non-empty runtime_id",
                code="RUNTIME_DESCRIPTOR_INVALID",
            )
        if not isinstance(self.display_name, str) or not self.display_name.strip():
            raise RuntimeErrorBase(
                "RuntimeDescriptor requires a non-empty display_name",
                code="RUNTIME_DESCRIPTOR_INVALID",
            )
        if self.descriptor_schema_version != DESCRIPTOR_SCHEMA_VERSION:
            raise RuntimeErrorBase(
                f"Unsupported descriptor schema version: {self.descriptor_schema_version}",
                code="RUNTIME_DESCRIPTOR_SCHEMA_UNSUPPORTED",
                context={"supported": DESCRIPTOR_SCHEMA_VERSION},
            )

    def operator(self, name: str) -> OperatorSupport | None:
        return next((o for o in self.operators if o.operator_name == name), None)

    def to_dict(self) -> dict[str, Any]:
        return {
            "descriptor_schema_version": self.descriptor_schema_version,
            "runtime_id": self.runtime_id,
            "display_name": self.display_name,
            "runtime_version_range": self.runtime_version_range,
            "supported_model_formats": list(self.supported_model_formats),
            "supported_dtypes": list(self.supported_dtypes),
            "supported_quantization": list(self.supported_quantization),
            "operators": [o.to_dict() for o in self.operators],
            "operator_coverage": self.operator_coverage.value,
            "supported_architectures": list(self.supported_architectures),
            "required_cpu_features": [f.value for f in self.required_cpu_features],
            "execution_models": [m.value for m in self.execution_models],
            "model_storage_modes": [m.value for m in self.model_storage_modes],
            "output_languages": [lang.value for lang in self.output_languages],
            "required_toolchain_capabilities": list(self.required_toolchain_capabilities),
            "python_packages": list(self.python_packages),
            "external_tools": list(self.external_tools),
            "licensing_notes": self.licensing_notes,
            "source": self.source.to_dict() if self.source else None,
            "verification_state": self.verification_state.value,
            "config_schema": self.config_schema.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RuntimeDescriptor:
        """Build a descriptor, rejecting unknown top-level keys."""
        if not isinstance(data, dict):
            raise RuntimeErrorBase(
                "Runtime descriptor root must be a mapping",
                code="RUNTIME_DESCRIPTOR_INVALID",
            )
        unknown = set(data) - ALLOWED_DESCRIPTOR_KEYS
        if unknown:
            raise RuntimeErrorBase(
                f"Unknown descriptor keys: {', '.join(sorted(unknown))}",
                code="RUNTIME_DESCRIPTOR_UNKNOWN_KEYS",
                context={"unknown": sorted(unknown)},
            )
        source = data.get("source")
        return cls(
            descriptor_schema_version=int(
                data.get("descriptor_schema_version", DESCRIPTOR_SCHEMA_VERSION)
            ),
            runtime_id=data["runtime_id"],
            display_name=data["display_name"],
            runtime_version_range=data.get("runtime_version_range", ""),
            supported_model_formats=tuple(data.get("supported_model_formats", [])),
            supported_dtypes=tuple(data.get("supported_dtypes", [])),
            supported_quantization=tuple(data.get("supported_quantization", [])),
            operators=tuple(OperatorSupport.from_dict(o) for o in data.get("operators", [])),
            operator_coverage=VerificationStatus(
                data.get("operator_coverage", VerificationStatus.UNKNOWN.value)
            ),
            supported_architectures=tuple(data.get("supported_architectures", [])),
            required_cpu_features=tuple(
                CpuFeature(f) for f in data.get("required_cpu_features", [])
            ),
            execution_models=tuple(
                ExecutionModel(m) for m in data.get("execution_models", [])
            ),
            model_storage_modes=tuple(
                ModelStorageMode(m) for m in data.get("model_storage_modes", [])
            ),
            output_languages=tuple(
                OutputLanguage(lang) for lang in data.get("output_languages", [])
            ),
            required_toolchain_capabilities=tuple(
                data.get("required_toolchain_capabilities", [])
            ),
            python_packages=tuple(data.get("python_packages", [])),
            external_tools=tuple(data.get("external_tools", [])),
            licensing_notes=data.get("licensing_notes", ""),
            source=SourceRef.from_dict(source) if source else None,
            verification_state=VerificationStatus(
                data.get("verification_state", VerificationStatus.UNKNOWN.value)
            ),
            config_schema=RuntimeConfigSchema.from_dict(data.get("config_schema")),
        )
