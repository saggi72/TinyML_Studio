"""Runtime domain: descriptors, adapter port, registry, compatibility."""

from tinyml.domain.runtime.adapter import (
    ConversionRequest,
    ConversionResult,
    DetectionContext,
    IntegrationRequest,
    IntegrationSpec,
    ModelArtifactVersionRef,
    ResourceEstimate,
    RuntimeAdapter,
    RuntimeInstallationRecord,
)
from tinyml.domain.runtime.compatibility import (
    CompatibilityCheckResult,
    CompatibilityReport,
    CompatibilityRequest,
    aggregate_status,
)
from tinyml.domain.runtime.descriptor import (
    ALLOWED_DESCRIPTOR_KEYS,
    DESCRIPTOR_SCHEMA_VERSION,
    CpuFeature,
    ExecutionModel,
    ModelStorageMode,
    OperatorSupport,
    OutputLanguage,
    RuntimeConfigSchema,
    RuntimeDescriptor,
    SourceRef,
)
from tinyml.domain.runtime.registry import RuntimeAdapterRegistry
from tinyml.domain.runtime.status import (
    REQUIRED_CHECKS,
    CheckId,
    CompatibilityStatus,
    RuntimeInstallationStatus,
)

__all__ = [
    "ALLOWED_DESCRIPTOR_KEYS",
    "DESCRIPTOR_SCHEMA_VERSION",
    "REQUIRED_CHECKS",
    "CheckId",
    "CompatibilityCheckResult",
    "CompatibilityReport",
    "CompatibilityRequest",
    "CompatibilityStatus",
    "ConversionRequest",
    "ConversionResult",
    "CpuFeature",
    "DetectionContext",
    "ExecutionModel",
    "IntegrationRequest",
    "IntegrationSpec",
    "ModelArtifactVersionRef",
    "ModelStorageMode",
    "OperatorSupport",
    "OutputLanguage",
    "ResourceEstimate",
    "RuntimeAdapter",
    "RuntimeAdapterRegistry",
    "RuntimeConfigSchema",
    "RuntimeDescriptor",
    "RuntimeInstallationRecord",
    "RuntimeInstallationStatus",
    "SourceRef",
    "aggregate_status",
]
