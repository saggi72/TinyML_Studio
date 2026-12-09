"""Hardware hierarchy profiles: Architecture → Family → Chip → Board → Target.

Each level is a separate entity. Lower levels may override or restrict higher levels but
never invent capabilities the chip does not declare. Unknown values stay ``None``.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import HardwareHierarchyError
from tinyml.domain.hardware.capabilities import (
    CommunicationInterface,
    CpuCapabilities,
    ExecutionMode,
    MemoryCapabilities,
    RuntimeCapability,
    StorageMode,
    ToolchainCapability,
)
from tinyml.domain.hardware.evidence import EvidenceBundle
from tinyml.domain.hardware.profile import VerificationStatus

HIERARCHY_SCHEMA_VERSION = 1


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _require_id(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise HardwareHierarchyError(
            f"Profile field '{field_name}' must be a non-empty string",
            code="HARDWARE_PROFILE_INVALID",
            context={"field": field_name},
        )
    return value


class TargetType(StrEnum):
    """Kind of deployment target."""

    MCU = "MCU"
    EMBEDDED_LINUX = "EMBEDDED_LINUX"
    EDGE_AI = "EDGE_AI"
    INDUSTRIAL_PC = "INDUSTRIAL_PC"


@dataclass
class ArchitectureProfile:
    """CPU/MCU architecture at the most general level."""

    architecture_id: str
    name: str
    instruction_set: str | None = None
    word_size_bits: int | None = None
    endianness: str | None = None
    address_space_bits: int | None = None
    supported_abi: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = HIERARCHY_SCHEMA_VERSION
    verification_status: VerificationStatus = VerificationStatus.NOT_VERIFIED
    source: str = "unknown"
    evidence: EvidenceBundle = field(default_factory=EvidenceBundle)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        _require_id(self.architecture_id, "architecture_id")
        _require_id(self.name, "name")
        for name in ("word_size_bits", "address_space_bits"):
            value = getattr(self, name)
            if value is not None and value <= 0:
                raise HardwareHierarchyError(
                    f"ArchitectureProfile.{name} must be positive when set",
                    code="HARDWARE_PROFILE_INVALID",
                    context={"field": name},
                )

    def to_dict(self) -> dict[str, Any]:
        return {
            "architecture_id": self.architecture_id,
            "name": self.name,
            "instruction_set": self.instruction_set,
            "word_size_bits": self.word_size_bits,
            "endianness": self.endianness,
            "address_space_bits": self.address_space_bits,
            "supported_abi": list(self.supported_abi),
            "metadata": self.metadata,
            "schema_version": self.schema_version,
            "verification_status": self.verification_status.value,
            "source": self.source,
            "evidence": self.evidence.to_list(),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ArchitectureProfile:
        return cls(
            architecture_id=data["architecture_id"],
            name=data["name"],
            instruction_set=data.get("instruction_set"),
            word_size_bits=data.get("word_size_bits"),
            endianness=data.get("endianness"),
            address_space_bits=data.get("address_space_bits"),
            supported_abi=tuple(data.get("supported_abi", [])),
            metadata=data.get("metadata", {}),
            schema_version=int(data.get("schema_version", HIERARCHY_SCHEMA_VERSION)),
            verification_status=VerificationStatus(
                data.get("verification_status", VerificationStatus.NOT_VERIFIED.value)
            ),
            source=data.get("source", "unknown"),
            evidence=EvidenceBundle.from_list(data.get("evidence")),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else _utc_now(),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else _utc_now(),
        )


@dataclass
class FamilyProfile:
    """Chip family within an architecture. Optional single-level parent link."""

    family_id: str
    name: str
    architecture_id: str
    description: str = ""
    parent_family_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = HIERARCHY_SCHEMA_VERSION
    verification_status: VerificationStatus = VerificationStatus.NOT_VERIFIED
    source: str = "unknown"
    evidence: EvidenceBundle = field(default_factory=EvidenceBundle)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        _require_id(self.family_id, "family_id")
        _require_id(self.name, "name")
        _require_id(self.architecture_id, "architecture_id")
        if self.parent_family_id is not None:
            _require_id(self.parent_family_id, "parent_family_id")
            if self.parent_family_id == self.family_id:
                raise HardwareHierarchyError(
                    "Family cannot be its own parent",
                    code="HARDWARE_INHERITANCE_CYCLE",
                    context={"family_id": self.family_id},
                )

    def to_dict(self) -> dict[str, Any]:
        return {
            "family_id": self.family_id,
            "name": self.name,
            "architecture_id": self.architecture_id,
            "description": self.description,
            "parent_family_id": self.parent_family_id,
            "metadata": self.metadata,
            "schema_version": self.schema_version,
            "verification_status": self.verification_status.value,
            "source": self.source,
            "evidence": self.evidence.to_list(),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FamilyProfile:
        return cls(
            family_id=data["family_id"],
            name=data["name"],
            architecture_id=data["architecture_id"],
            description=data.get("description", ""),
            parent_family_id=data.get("parent_family_id"),
            metadata=data.get("metadata", {}),
            schema_version=int(data.get("schema_version", HIERARCHY_SCHEMA_VERSION)),
            verification_status=VerificationStatus(
                data.get("verification_status", VerificationStatus.NOT_VERIFIED.value)
            ),
            source=data.get("source", "unknown"),
            evidence=EvidenceBundle.from_list(data.get("evidence")),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else _utc_now(),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else _utc_now(),
        )


@dataclass
class ChipProfile:
    """Specific chip. Capacities are nominal; usable capacity is never assumed."""

    chip_id: str
    manufacturer: str
    family_id: str
    architecture_id: str
    part_number: str
    cpu: CpuCapabilities = field(default_factory=CpuCapabilities)
    memory: MemoryCapabilities = field(default_factory=MemoryCapabilities)
    peripheral_capabilities: tuple[CommunicationInterface, ...] = ()
    toolchain_capabilities: tuple[ToolchainCapability, ...] = ()
    runtime_capabilities: tuple[RuntimeCapability, ...] = ()
    execution_modes: tuple[ExecutionMode, ...] = ()
    storage_modes: tuple[StorageMode, ...] = ()
    communication_interfaces: tuple[CommunicationInterface, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = HIERARCHY_SCHEMA_VERSION
    verification_status: VerificationStatus = VerificationStatus.NOT_VERIFIED
    source: str = "unknown"
    evidence: EvidenceBundle = field(default_factory=EvidenceBundle)
    last_verified_at: datetime | None = None
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        for name in ("chip_id", "manufacturer", "family_id", "architecture_id", "part_number"):
            _require_id(getattr(self, name), name)

    def to_dict(self) -> dict[str, Any]:
        return {
            "chip_id": self.chip_id,
            "manufacturer": self.manufacturer,
            "family_id": self.family_id,
            "architecture_id": self.architecture_id,
            "part_number": self.part_number,
            "cpu": self.cpu.to_dict(),
            "memory": self.memory.to_dict(),
            "peripheral_capabilities": [p.value for p in self.peripheral_capabilities],
            "toolchain_capabilities": [t.to_dict() for t in self.toolchain_capabilities],
            "runtime_capabilities": [r.to_dict() for r in self.runtime_capabilities],
            "execution_modes": [m.value for m in self.execution_modes],
            "storage_modes": [s.value for s in self.storage_modes],
            "communication_interfaces": [c.value for c in self.communication_interfaces],
            "metadata": self.metadata,
            "schema_version": self.schema_version,
            "verification_status": self.verification_status.value,
            "source": self.source,
            "evidence": self.evidence.to_list(),
            "last_verified_at": (
                self.last_verified_at.isoformat() if self.last_verified_at else None
            ),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ChipProfile:
        last_verified = data.get("last_verified_at")
        return cls(
            chip_id=data["chip_id"],
            manufacturer=data["manufacturer"],
            family_id=data["family_id"],
            architecture_id=data["architecture_id"],
            part_number=data["part_number"],
            cpu=CpuCapabilities.from_dict(data.get("cpu")),
            memory=MemoryCapabilities.from_dict(data.get("memory")),
            peripheral_capabilities=tuple(
                CommunicationInterface(p) for p in data.get("peripheral_capabilities", [])
            ),
            toolchain_capabilities=tuple(
                ToolchainCapability.from_dict(t) for t in data.get("toolchain_capabilities", [])
            ),
            runtime_capabilities=tuple(
                RuntimeCapability.from_dict(r) for r in data.get("runtime_capabilities", [])
            ),
            execution_modes=tuple(ExecutionMode(m) for m in data.get("execution_modes", [])),
            storage_modes=tuple(StorageMode(s) for s in data.get("storage_modes", [])),
            communication_interfaces=tuple(
                CommunicationInterface(c) for c in data.get("communication_interfaces", [])
            ),
            metadata=data.get("metadata", {}),
            schema_version=int(data.get("schema_version", HIERARCHY_SCHEMA_VERSION)),
            verification_status=VerificationStatus(
                data.get("verification_status", VerificationStatus.NOT_VERIFIED.value)
            ),
            source=data.get("source", "unknown"),
            evidence=EvidenceBundle.from_list(data.get("evidence")),
            last_verified_at=datetime.fromisoformat(last_verified) if last_verified else None,
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else _utc_now(),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else _utc_now(),
        )


@dataclass
class BoardProfile:
    """Specific board. May restrict chip capabilities; never adds unsupported ones."""

    board_id: str
    manufacturer: str
    name: str
    chip_id: str
    board_revision: str | None = None
    memory: MemoryCapabilities = field(default_factory=MemoryCapabilities)
    peripherals: tuple[CommunicationInterface, ...] = ()
    communication_interfaces: tuple[CommunicationInterface, ...] = ()
    debug_interfaces: tuple[str, ...] = ()
    programming_interfaces: tuple[str, ...] = ()
    power_constraints: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = HIERARCHY_SCHEMA_VERSION
    verification_status: VerificationStatus = VerificationStatus.NOT_VERIFIED
    source: str = "unknown"
    evidence: EvidenceBundle = field(default_factory=EvidenceBundle)
    last_verified_at: datetime | None = None
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        for name in ("board_id", "manufacturer", "name", "chip_id"):
            _require_id(getattr(self, name), name)

    def to_dict(self) -> dict[str, Any]:
        return {
            "board_id": self.board_id,
            "manufacturer": self.manufacturer,
            "name": self.name,
            "chip_id": self.chip_id,
            "board_revision": self.board_revision,
            "memory": self.memory.to_dict(),
            "peripherals": [p.value for p in self.peripherals],
            "communication_interfaces": [c.value for c in self.communication_interfaces],
            "debug_interfaces": list(self.debug_interfaces),
            "programming_interfaces": list(self.programming_interfaces),
            "power_constraints": self.power_constraints,
            "metadata": self.metadata,
            "schema_version": self.schema_version,
            "verification_status": self.verification_status.value,
            "source": self.source,
            "evidence": self.evidence.to_list(),
            "last_verified_at": (
                self.last_verified_at.isoformat() if self.last_verified_at else None
            ),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BoardProfile:
        last_verified = data.get("last_verified_at")
        return cls(
            board_id=data["board_id"],
            manufacturer=data["manufacturer"],
            name=data["name"],
            chip_id=data["chip_id"],
            board_revision=data.get("board_revision"),
            memory=MemoryCapabilities.from_dict(data.get("memory")),
            peripherals=tuple(CommunicationInterface(p) for p in data.get("peripherals", [])),
            communication_interfaces=tuple(
                CommunicationInterface(c) for c in data.get("communication_interfaces", [])
            ),
            debug_interfaces=tuple(data.get("debug_interfaces", [])),
            programming_interfaces=tuple(data.get("programming_interfaces", [])),
            power_constraints=data.get("power_constraints", {}),
            metadata=data.get("metadata", {}),
            schema_version=int(data.get("schema_version", HIERARCHY_SCHEMA_VERSION)),
            verification_status=VerificationStatus(
                data.get("verification_status", VerificationStatus.NOT_VERIFIED.value)
            ),
            source=data.get("source", "unknown"),
            evidence=EvidenceBundle.from_list(data.get("evidence")),
            last_verified_at=datetime.fromisoformat(last_verified) if last_verified else None,
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else _utc_now(),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else _utc_now(),
        )


@dataclass
class TargetProfile:
    """Effective deployment target assembled by the resolver.

    Stores references plus the resolved snapshot; it does not duplicate every chip/board
    field. ``effective_capabilities`` and ``effective_resources`` are resolver output.
    """

    target_id: str
    name: str
    target_type: TargetType
    architecture_id: str
    family_id: str
    chip_id: str
    board_id: str | None = None
    effective_capabilities: dict[str, Any] = field(default_factory=dict)
    effective_resources: dict[str, Any] = field(default_factory=dict)
    supported_execution_modes: tuple[ExecutionMode, ...] = ()
    supported_storage_modes: tuple[StorageMode, ...] = ()
    supported_toolchains: tuple[str, ...] = ()
    supported_runtimes: tuple[str, ...] = ()
    compatibility_metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = HIERARCHY_SCHEMA_VERSION
    profile_version: int = 1
    verification_status: VerificationStatus = VerificationStatus.NOT_VERIFIED
    source: str = "unknown"
    evidence: EvidenceBundle = field(default_factory=EvidenceBundle)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        for name in ("target_id", "name", "architecture_id", "family_id", "chip_id"):
            _require_id(getattr(self, name), name)
        if self.profile_version < 1:
            raise HardwareHierarchyError(
                "Target profile_version must be >= 1",
                code="HARDWARE_PROFILE_INVALID",
                context={"field": "profile_version"},
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_id": self.target_id,
            "name": self.name,
            "target_type": self.target_type.value,
            "architecture_id": self.architecture_id,
            "family_id": self.family_id,
            "chip_id": self.chip_id,
            "board_id": self.board_id,
            "effective_capabilities": self.effective_capabilities,
            "effective_resources": self.effective_resources,
            "supported_execution_modes": [m.value for m in self.supported_execution_modes],
            "supported_storage_modes": [s.value for s in self.supported_storage_modes],
            "supported_toolchains": list(self.supported_toolchains),
            "supported_runtimes": list(self.supported_runtimes),
            "compatibility_metadata": self.compatibility_metadata,
            "schema_version": self.schema_version,
            "profile_version": self.profile_version,
            "verification_status": self.verification_status.value,
            "source": self.source,
            "evidence": self.evidence.to_list(),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TargetProfile:
        return cls(
            target_id=data["target_id"],
            name=data["name"],
            target_type=TargetType(data["target_type"]),
            architecture_id=data["architecture_id"],
            family_id=data["family_id"],
            chip_id=data["chip_id"],
            board_id=data.get("board_id"),
            effective_capabilities=data.get("effective_capabilities", {}),
            effective_resources=data.get("effective_resources", {}),
            supported_execution_modes=tuple(
                ExecutionMode(m) for m in data.get("supported_execution_modes", [])
            ),
            supported_storage_modes=tuple(
                StorageMode(s) for s in data.get("supported_storage_modes", [])
            ),
            supported_toolchains=tuple(data.get("supported_toolchains", [])),
            supported_runtimes=tuple(data.get("supported_runtimes", [])),
            compatibility_metadata=data.get("compatibility_metadata", {}),
            schema_version=int(data.get("schema_version", HIERARCHY_SCHEMA_VERSION)),
            profile_version=int(data.get("profile_version", 1)),
            verification_status=VerificationStatus(
                data.get("verification_status", VerificationStatus.NOT_VERIFIED.value)
            ),
            source=data.get("source", "unknown"),
            evidence=EvidenceBundle.from_list(data.get("evidence")),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else _utc_now(),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else _utc_now(),
        )


def new_id() -> str:
    """Generate a new profile identifier."""
    return uuid.uuid4().hex
