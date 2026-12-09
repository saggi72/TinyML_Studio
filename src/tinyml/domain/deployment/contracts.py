"""Deployment contracts.

Phase 01 defines the interfaces only. No adapter may report success without a real
implementation: unimplemented operations must return ``NOT_SUPPORTED`` or
``NOT_IMPLEMENTED`` results.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class DeploymentMode(StrEnum):
    """Deployment strategy."""

    MODEL_EXPORT = "model_export"
    NATIVE_SOURCE = "native_source"


class SourceLanguage(StrEnum):
    """Generated source language for native deployment."""

    C = "c"
    CPP = "cpp"


@dataclass(frozen=True)
class AdapterCapability:
    """Declared capability of a deployment adapter."""

    name: str
    supported: bool
    detail: str = ""


@dataclass(frozen=True)
class DeploymentRequest:
    """Input contract shared by deployment adapters."""

    model_id: str
    target_id: str
    mode: DeploymentMode
    language: SourceLanguage | None = None
    quantization: str | None = None
    options: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DeploymentResult:
    """Output contract shared by deployment adapters."""

    ok: bool
    status: str
    message: str = ""
    artifacts: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


class DeploymentAdapter(ABC):
    """Base contract for all deployment adapters."""

    #: Unique adapter identifier.
    adapter_id: str = ""

    @abstractmethod
    def capabilities(self) -> list[AdapterCapability]:
        """Declare what this adapter can do."""

    @abstractmethod
    def supports(self, request: DeploymentRequest) -> bool:
        """Return ``True`` when this adapter can handle ``request``."""

    @abstractmethod
    def execute(self, request: DeploymentRequest) -> DeploymentResult:
        """Run the adapter. Must never fake success."""


class ModelExporter(DeploymentAdapter):
    """Exports a trained model to an intermediate representation (e.g. ONNX)."""


class ModelConverter(DeploymentAdapter):
    """Converts an intermediate representation to a target runtime format."""


class RuntimeAdapter(DeploymentAdapter):
    """Integrates a runtime on the target (ONNX Runtime, TFLite Micro, ...)."""


class CompilerAdapter(DeploymentAdapter):
    """Invokes a target toolchain to build generated sources."""


class CodeGenerator(DeploymentAdapter):
    """Generates C/C++ source code from a model graph."""


class HardwareAdapter(DeploymentAdapter):
    """Communicates with physical hardware (flash, run, measure)."""


class DeploymentPackager(DeploymentAdapter):
    """Assembles a deployment package with manifest and artifacts."""


class BenchmarkAdapter(DeploymentAdapter):
    """Measures runtime performance on a target."""
