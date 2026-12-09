"""Hardware target profile domain models.

Profiles describe a deployment target. Unverified values must stay ``None`` or be marked
``NOT_VERIFIED``/``UNKNOWN``; the model never invents hardware specifications.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

HARDWARE_PROFILE_SCHEMA_VERSION = 1


class HardwareCategory(StrEnum):
    MCU = "mcu"
    EMBEDDED_LINUX = "embedded_linux"
    EDGE_AI = "edge_ai"
    INDUSTRIAL_PC = "industrial_pc"


class VerificationStatus(StrEnum):
    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    NOT_VERIFIED = "NOT_VERIFIED"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"


@dataclass(frozen=True)
class SourceInformation:
    """Provenance of a profile value."""

    source: str = "unknown"
    reference: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"source": self.source, "reference": self.reference}

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> SourceInformation:
        data = data or {}
        return cls(source=data.get("source", "unknown"), reference=data.get("reference", ""))


@dataclass
class HardwareProfile:
    """Deployment target profile.

    Numeric fields are ``None`` when the value is not verified for the specific board.
    """

    target_id: str
    manufacturer: str
    board_name: str
    chip_name: str
    category: HardwareCategory
    architecture: str
    cpu: str | None = None
    ram_bytes: int | None = None
    flash_bytes: int | None = None
    compiler: str | None = None
    runtime: str | None = None
    supported_formats: list[str] = field(default_factory=list)
    supported_operators: list[str] = field(default_factory=list)
    supported_data_types: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    schema_version: int = HARDWARE_PROFILE_SCHEMA_VERSION
    verification_status: VerificationStatus = VerificationStatus.NOT_VERIFIED
    source_information: SourceInformation = field(default_factory=SourceInformation)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_id": self.target_id,
            "manufacturer": self.manufacturer,
            "board_name": self.board_name,
            "chip_name": self.chip_name,
            "category": self.category.value,
            "architecture": self.architecture,
            "cpu": self.cpu,
            "ram_bytes": self.ram_bytes,
            "flash_bytes": self.flash_bytes,
            "compiler": self.compiler,
            "runtime": self.runtime,
            "supported_formats": self.supported_formats,
            "supported_operators": self.supported_operators,
            "supported_data_types": self.supported_data_types,
            "capabilities": self.capabilities,
            "schema_version": self.schema_version,
            "verification_status": self.verification_status.value,
            "source_information": self.source_information.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HardwareProfile:
        return cls(
            target_id=data["target_id"],
            manufacturer=data["manufacturer"],
            board_name=data["board_name"],
            chip_name=data["chip_name"],
            category=HardwareCategory(data["category"]),
            architecture=data["architecture"],
            cpu=data.get("cpu"),
            ram_bytes=data.get("ram_bytes"),
            flash_bytes=data.get("flash_bytes"),
            compiler=data.get("compiler"),
            runtime=data.get("runtime"),
            supported_formats=list(data.get("supported_formats", [])),
            supported_operators=list(data.get("supported_operators", [])),
            supported_data_types=list(data.get("supported_data_types", [])),
            capabilities=list(data.get("capabilities", [])),
            schema_version=int(data.get("schema_version", HARDWARE_PROFILE_SCHEMA_VERSION)),
            verification_status=VerificationStatus(
                data.get("verification_status", VerificationStatus.NOT_VERIFIED.value)
            ),
            source_information=SourceInformation.from_dict(data.get("source_information")),
        )
