"""Model inspector port and registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any

from tinyml.core.exceptions import ModelInspectionError
from tinyml.domain.model_artifact.operators import OperatorManifest
from tinyml.domain.model_artifact.quantization import QuantizationMetadata
from tinyml.domain.model_artifact.schemas import ModelInputSchema, ModelOutputSchema


class DependencyStatus(StrEnum):
    """Whether an inspector's dependencies are available."""

    AVAILABLE = "AVAILABLE"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    DISABLED = "DISABLED"


@dataclass(frozen=True)
class InspectorMetadata:
    """Declared capabilities of an inspector."""

    inspector_id: str
    supported_formats: tuple[str, ...]
    supported_versions: tuple[str, ...] = ()
    dependency_status: DependencyStatus = DependencyStatus.AVAILABLE
    supported_features: frozenset[str] = frozenset()
    limitations: tuple[str, ...] = ()


@dataclass
class InspectionResult:
    """Output of a model inspection."""

    model_id: str
    inspector_id: str
    format_id: str
    input_schema: tuple[ModelInputSchema, ...] = ()
    output_schema: tuple[ModelOutputSchema, ...] = ()
    operators: OperatorManifest = field(default_factory=OperatorManifest)
    dtypes: tuple[str, ...] = ()
    shapes: tuple[tuple[int, ...], ...] = ()
    quantization: QuantizationMetadata = field(default_factory=QuantizationMetadata)
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "inspector_id": self.inspector_id,
            "format_id": self.format_id,
            "input_schema": [s.to_dict() for s in self.input_schema],
            "output_schema": [s.to_dict() for s in self.output_schema],
            "operators": self.operators.to_list(),
            "dtypes": list(self.dtypes),
            "shapes": [list(s) for s in self.shapes],
            "quantization": self.quantization.to_dict(),
            "warnings": self.warnings,
            "metadata": self.metadata,
        }


class ModelInspector(ABC):
    """Adapter contract for model format inspection.

    Inspectors must never execute model code, never deserialize untrusted pickle, and
    never claim capabilities they do not have.
    """

    @abstractmethod
    def metadata(self) -> InspectorMetadata: ...

    @abstractmethod
    def can_inspect(self, path: Path, format_id: str) -> bool: ...

    @abstractmethod
    def inspect(self, model_id: str, path: Path) -> InspectionResult: ...

    @abstractmethod
    def extract_input_schema(self, path: Path) -> tuple[ModelInputSchema, ...]: ...

    @abstractmethod
    def extract_output_schema(self, path: Path) -> tuple[ModelOutputSchema, ...]: ...

    @abstractmethod
    def extract_operators(self, path: Path) -> OperatorManifest: ...

    @abstractmethod
    def extract_dtypes(self, path: Path) -> tuple[str, ...]: ...

    @abstractmethod
    def extract_shapes(self, path: Path) -> tuple[tuple[int, ...], ...]: ...

    @abstractmethod
    def extract_quantization(self, path: Path) -> QuantizationMetadata: ...

    @abstractmethod
    def validate_artifact(self, path: Path) -> bool: ...


class ModelInspectorRegistry:
    """Dependency-injected registry of model inspectors."""

    def __init__(self) -> None:
        self._inspectors: dict[str, ModelInspector] = {}

    def register(self, inspector: ModelInspector) -> None:
        meta = inspector.metadata()
        if not meta.inspector_id:
            raise ModelInspectionError(
                "Inspector requires a non-empty inspector_id",
                code="MODEL_INSPECTOR_INVALID",
            )
        if meta.inspector_id in self._inspectors:
            raise ModelInspectionError(
                f"Duplicate inspector registration: {meta.inspector_id}",
                code="MODEL_INSPECTOR_DUPLICATE",
            )
        self._inspectors[meta.inspector_id] = inspector

    def unregister(self, inspector_id: str) -> None:
        self._inspectors.pop(inspector_id, None)

    def list_inspectors(self) -> list[InspectorMetadata]:
        return sorted(
            (i.metadata() for i in self._inspectors.values()), key=lambda m: m.inspector_id
        )

    def resolve(self, format_id: str) -> ModelInspector:
        """Return an available inspector for ``format_id``."""
        for inspector in self._inspectors.values():
            meta = inspector.metadata()
            if format_id in meta.supported_formats:
                if meta.dependency_status == DependencyStatus.DEPENDENCY_MISSING:
                    raise ModelInspectionError(
                        f"Inspector for {format_id} has missing dependencies",
                        code="MODEL_INSPECTOR_DEPENDENCY_MISSING",
                        context={"inspector_id": meta.inspector_id},
                    )
                if meta.dependency_status == DependencyStatus.DISABLED:
                    raise ModelInspectionError(
                        f"Inspector for {format_id} is disabled",
                        code="MODEL_INSPECTOR_DISABLED",
                        context={"inspector_id": meta.inspector_id},
                    )
                return inspector
        raise ModelInspectionError(
            f"No inspector available for format: {format_id}",
            code="MODEL_INSPECTOR_NOT_FOUND",
            context={"format_id": format_id},
        )

    def __len__(self) -> int:
        return len(self._inspectors)
