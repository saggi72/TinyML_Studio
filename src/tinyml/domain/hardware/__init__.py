"""Hardware target profile domain models, hierarchy, resolver and registry."""

from tinyml.domain.hardware.capabilities import (
    CommunicationInterface,
    CpuCapabilities,
    Endianness,
    ExecutionMode,
    MemoryCapabilities,
    RuntimeCapability,
    StorageMode,
    ToolchainCapability,
)
from tinyml.domain.hardware.evidence import Evidence, EvidenceBundle
from tinyml.domain.hardware.hierarchy import (
    HIERARCHY_SCHEMA_VERSION,
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    FamilyProfile,
    TargetProfile,
    TargetType,
    new_id,
)
from tinyml.domain.hardware.hierarchy_repository import HardwareHierarchyRepository
from tinyml.domain.hardware.profile import (
    HARDWARE_PROFILE_SCHEMA_VERSION,
    HardwareCategory,
    HardwareProfile,
    VerificationStatus,
)
from tinyml.domain.hardware.registry import HardwareProfileRegistry
from tinyml.domain.hardware.resolver import (
    CapabilityResolver,
    ResolutionReport,
    ResolutionStatus,
    ResolvedValue,
    SourceLevel,
    build_target_from_hierarchy,
)
from tinyml.domain.hardware.validation import (
    Severity,
    TargetProfileValidator,
    ValidationIssue,
    ValidationReport,
)

__all__ = [
    "HIERARCHY_SCHEMA_VERSION",
    "HARDWARE_PROFILE_SCHEMA_VERSION",
    "ArchitectureProfile",
    "BoardProfile",
    "CapabilityResolver",
    "ChipProfile",
    "CommunicationInterface",
    "CpuCapabilities",
    "Endianness",
    "Evidence",
    "EvidenceBundle",
    "ExecutionMode",
    "FamilyProfile",
    "HardwareCategory",
    "HardwareHierarchyRepository",
    "HardwareProfile",
    "HardwareProfileRegistry",
    "MemoryCapabilities",
    "ResolutionReport",
    "ResolutionStatus",
    "ResolvedValue",
    "RuntimeCapability",
    "Severity",
    "SourceLevel",
    "StorageMode",
    "TargetProfile",
    "TargetProfileValidator",
    "TargetType",
    "ToolchainCapability",
    "ValidationIssue",
    "ValidationReport",
    "VerificationStatus",
    "build_target_from_hierarchy",
    "new_id",
]
