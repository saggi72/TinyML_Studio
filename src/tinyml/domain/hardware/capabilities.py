"""Capability metadata for hardware targets.

Capabilities are declarative data, never hardcoded chip-name logic. Unknown values stay
``None`` and are reported as ``UNKNOWN`` by the resolver.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ExecutionMode(StrEnum):
    """How firmware executes on the target."""

    BARE_METAL = "BARE_METAL"
    FREERTOS = "FREERTOS"


class StorageMode(StrEnum):
    """Where a model artifact can live on the target."""

    EMBEDDED_MODEL = "EMBEDDED_MODEL"
    INTERNAL_FLASH = "INTERNAL_FLASH"
    EXTERNAL_FLASH = "EXTERNAL_FLASH"
    SD_CARD = "SD_CARD"
    FILESYSTEM = "FILESYSTEM"
    OTHER = "OTHER"


class CommunicationInterface(StrEnum):
    """Physical communication interfaces."""

    UART = "UART"
    SPI = "SPI"
    I2C = "I2C"
    CAN = "CAN"
    USB = "USB"
    ETHERNET = "ETHERNET"
    WIFI = "WIFI"
    BLUETOOTH = "BLUETOOTH"
    OTHER = "OTHER"


class Endianness(StrEnum):
    LITTLE = "LITTLE"
    BIG = "BIG"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class CpuCapabilities:
    """CPU-level capabilities. ``None`` means not verified."""

    architecture: str | None = None
    instruction_set: str | None = None
    word_size_bits: int | None = None
    frequency_hz: int | None = None
    core_count: int | None = None
    fpu: bool | None = None
    dsp: bool | None = None
    simd: bool | None = None
    cache_bytes: int | None = None
    accelerator: str | None = None

    def __post_init__(self) -> None:
        for name in ("word_size_bits", "frequency_hz", "core_count", "cache_bytes"):
            value = getattr(self, name)
            if value is not None and value <= 0:
                raise ValueError(f"CpuCapabilities.{name} must be positive when set")

    def to_dict(self) -> dict[str, Any]:
        return {
            "architecture": self.architecture,
            "instruction_set": self.instruction_set,
            "word_size_bits": self.word_size_bits,
            "frequency_hz": self.frequency_hz,
            "core_count": self.core_count,
            "fpu": self.fpu,
            "dsp": self.dsp,
            "simd": self.simd,
            "cache_bytes": self.cache_bytes,
            "accelerator": self.accelerator,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> CpuCapabilities:
        data = data or {}
        return cls(
            architecture=data.get("architecture"),
            instruction_set=data.get("instruction_set"),
            word_size_bits=data.get("word_size_bits"),
            frequency_hz=data.get("frequency_hz"),
            core_count=data.get("core_count"),
            fpu=data.get("fpu"),
            dsp=data.get("dsp"),
            simd=data.get("simd"),
            cache_bytes=data.get("cache_bytes"),
            accelerator=data.get("accelerator"),
        )


@dataclass(frozen=True)
class MemoryCapabilities:
    """Memory capabilities in bytes.

    Physical capacity, reserved capacity and application budget are distinct values and
    are never summed across hierarchy levels.
    """

    internal_ram_bytes: int | None = None
    internal_flash_bytes: int | None = None
    external_ram_bytes: int | None = None
    external_flash_bytes: int | None = None
    reserved_ram_bytes: int | None = None
    reserved_flash_bytes: int | None = None
    application_ram_budget_bytes: int | None = None
    application_flash_budget_bytes: int | None = None
    memory_type: str | None = None
    memory_bus: str | None = None
    memory_alignment_bytes: int | None = None
    access_constraints: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in (
            "internal_ram_bytes",
            "internal_flash_bytes",
            "external_ram_bytes",
            "external_flash_bytes",
            "reserved_ram_bytes",
            "reserved_flash_bytes",
            "application_ram_budget_bytes",
            "application_flash_budget_bytes",
            "memory_alignment_bytes",
        ):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise ValueError(f"MemoryCapabilities.{name} must not be negative")

    def to_dict(self) -> dict[str, Any]:
        return {
            "internal_ram_bytes": self.internal_ram_bytes,
            "internal_flash_bytes": self.internal_flash_bytes,
            "external_ram_bytes": self.external_ram_bytes,
            "external_flash_bytes": self.external_flash_bytes,
            "reserved_ram_bytes": self.reserved_ram_bytes,
            "reserved_flash_bytes": self.reserved_flash_bytes,
            "application_ram_budget_bytes": self.application_ram_budget_bytes,
            "application_flash_budget_bytes": self.application_flash_budget_bytes,
            "memory_type": self.memory_type,
            "memory_bus": self.memory_bus,
            "memory_alignment_bytes": self.memory_alignment_bytes,
            "access_constraints": list(self.access_constraints),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> MemoryCapabilities:
        data = data or {}
        return cls(
            internal_ram_bytes=data.get("internal_ram_bytes"),
            internal_flash_bytes=data.get("internal_flash_bytes"),
            external_ram_bytes=data.get("external_ram_bytes"),
            external_flash_bytes=data.get("external_flash_bytes"),
            reserved_ram_bytes=data.get("reserved_ram_bytes"),
            reserved_flash_bytes=data.get("reserved_flash_bytes"),
            application_ram_budget_bytes=data.get("application_ram_budget_bytes"),
            application_flash_budget_bytes=data.get("application_flash_budget_bytes"),
            memory_type=data.get("memory_type"),
            memory_bus=data.get("memory_bus"),
            memory_alignment_bytes=data.get("memory_alignment_bytes"),
            access_constraints=tuple(data.get("access_constraints", [])),
        )


@dataclass(frozen=True)
class RuntimeCapability:
    """Metadata describing what a runtime can execute. Not a runtime adapter."""

    runtime_id: str
    supported_architectures: tuple[str, ...] = ()
    supported_model_formats: tuple[str, ...] = ()
    supported_operators: tuple[str, ...] = ()
    supported_dtypes: tuple[str, ...] = ()
    supported_quantization: tuple[str, ...] = ()
    supported_execution_modes: tuple[ExecutionMode, ...] = ()
    memory_requirements: dict[str, Any] = field(default_factory=dict)
    toolchain_requirements: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.runtime_id, str) or not self.runtime_id.strip():
            raise ValueError("RuntimeCapability requires a non-empty runtime_id")

    def to_dict(self) -> dict[str, Any]:
        return {
            "runtime_id": self.runtime_id,
            "supported_architectures": list(self.supported_architectures),
            "supported_model_formats": list(self.supported_model_formats),
            "supported_operators": list(self.supported_operators),
            "supported_dtypes": list(self.supported_dtypes),
            "supported_quantization": list(self.supported_quantization),
            "supported_execution_modes": [m.value for m in self.supported_execution_modes],
            "memory_requirements": self.memory_requirements,
            "toolchain_requirements": list(self.toolchain_requirements),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RuntimeCapability:
        return cls(
            runtime_id=data["runtime_id"],
            supported_architectures=tuple(data.get("supported_architectures", [])),
            supported_model_formats=tuple(data.get("supported_model_formats", [])),
            supported_operators=tuple(data.get("supported_operators", [])),
            supported_dtypes=tuple(data.get("supported_dtypes", [])),
            supported_quantization=tuple(data.get("supported_quantization", [])),
            supported_execution_modes=tuple(
                ExecutionMode(m) for m in data.get("supported_execution_modes", [])
            ),
            memory_requirements=data.get("memory_requirements", {}),
            toolchain_requirements=tuple(data.get("toolchain_requirements", [])),
        )


@dataclass(frozen=True)
class ToolchainCapability:
    """Metadata describing a compiler toolchain. No build is performed in ADP-M01."""

    compiler_id: str
    compiler_family: str | None = None
    supported_architectures: tuple[str, ...] = ()
    supported_languages: tuple[str, ...] = ()
    supported_standards: tuple[str, ...] = ()
    supported_abi: tuple[str, ...] = ()
    supported_optimization_levels: tuple[str, ...] = ()
    linker_support: bool | None = None
    debug_support: bool | None = None
    version_constraints: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.compiler_id, str) or not self.compiler_id.strip():
            raise ValueError("ToolchainCapability requires a non-empty compiler_id")

    def to_dict(self) -> dict[str, Any]:
        return {
            "compiler_id": self.compiler_id,
            "compiler_family": self.compiler_family,
            "supported_architectures": list(self.supported_architectures),
            "supported_languages": list(self.supported_languages),
            "supported_standards": list(self.supported_standards),
            "supported_abi": list(self.supported_abi),
            "supported_optimization_levels": list(self.supported_optimization_levels),
            "linker_support": self.linker_support,
            "debug_support": self.debug_support,
            "version_constraints": self.version_constraints,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ToolchainCapability:
        return cls(
            compiler_id=data["compiler_id"],
            compiler_family=data.get("compiler_family"),
            supported_architectures=tuple(data.get("supported_architectures", [])),
            supported_languages=tuple(data.get("supported_languages", [])),
            supported_standards=tuple(data.get("supported_standards", [])),
            supported_abi=tuple(data.get("supported_abi", [])),
            supported_optimization_levels=tuple(data.get("supported_optimization_levels", [])),
            linker_support=data.get("linker_support"),
            debug_support=data.get("debug_support"),
            version_constraints=data.get("version_constraints"),
        )
