"""ONNX inspector stub.

ONNX inspection requires the optional ``onnx`` package. When it is absent the inspector
reports ``DEPENDENCY_MISSING`` and never fabricates operator extraction.
"""

from __future__ import annotations

from pathlib import Path

from tinyml.core.exceptions import ModelInspectionError
from tinyml.domain.model_artifact.inspector import (
    DependencyStatus,
    InspectionResult,
    InspectorMetadata,
    ModelInspector,
)
from tinyml.domain.model_artifact.operators import OperatorManifest
from tinyml.domain.model_artifact.quantization import QuantizationMetadata
from tinyml.domain.model_artifact.schemas import ModelInputSchema, ModelOutputSchema

ONNX_FORMAT_ID = "ONNX"


def _onnx_available() -> bool:
    try:
        import onnx  # noqa: F401
    except ImportError:
        return False
    return True


class OnnxInspector(ModelInspector):
    """ONNX inspector. Reports DEPENDENCY_MISSING when ``onnx`` is not installed."""

    def metadata(self) -> InspectorMetadata:
        available = _onnx_available()
        return InspectorMetadata(
            inspector_id="onnx",
            supported_formats=(ONNX_FORMAT_ID,),
            supported_versions=(),
            dependency_status=(
                DependencyStatus.AVAILABLE if available else DependencyStatus.DEPENDENCY_MISSING
            ),
            supported_features=frozenset({"input_schema", "output_schema", "operators"})
            if available
            else frozenset(),
            limitations=(
                "requires the optional 'onnx' package",
                "operator extraction not implemented in ADP-M02",
            ),
        )

    def _require_dependency(self) -> None:
        if not _onnx_available():
            raise ModelInspectionError(
                "ONNX inspection requires the optional 'onnx' package",
                code="MODEL_INSPECTOR_DEPENDENCY_MISSING",
                context={"package": "onnx"},
            )

    def can_inspect(self, path: Path, format_id: str) -> bool:
        return format_id == ONNX_FORMAT_ID and path.is_file() and _onnx_available()

    def inspect(self, model_id: str, path: Path) -> InspectionResult:
        self._require_dependency()
        raise ModelInspectionError(
            "ONNX operator extraction is not implemented in ADP-M02",
            code="MODEL_INSPECTOR_NOT_IMPLEMENTED",
        )

    def extract_input_schema(self, path: Path) -> tuple[ModelInputSchema, ...]:
        self._require_dependency()
        raise ModelInspectionError(
            "ONNX input extraction is not implemented in ADP-M02",
            code="MODEL_INSPECTOR_NOT_IMPLEMENTED",
        )

    def extract_output_schema(self, path: Path) -> tuple[ModelOutputSchema, ...]:
        self._require_dependency()
        raise ModelInspectionError(
            "ONNX output extraction is not implemented in ADP-M02",
            code="MODEL_INSPECTOR_NOT_IMPLEMENTED",
        )

    def extract_operators(self, path: Path) -> OperatorManifest:
        self._require_dependency()
        raise ModelInspectionError(
            "ONNX operator extraction is not implemented in ADP-M02",
            code="MODEL_INSPECTOR_NOT_IMPLEMENTED",
        )

    def extract_dtypes(self, path: Path) -> tuple[str, ...]:
        self._require_dependency()
        raise ModelInspectionError(
            "ONNX dtype extraction is not implemented in ADP-M02",
            code="MODEL_INSPECTOR_NOT_IMPLEMENTED",
        )

    def extract_shapes(self, path: Path) -> tuple[tuple[int, ...], ...]:
        self._require_dependency()
        raise ModelInspectionError(
            "ONNX shape extraction is not implemented in ADP-M02",
            code="MODEL_INSPECTOR_NOT_IMPLEMENTED",
        )

    def extract_quantization(self, path: Path) -> QuantizationMetadata:
        self._require_dependency()
        raise ModelInspectionError(
            "ONNX quantization extraction is not implemented in ADP-M02",
            code="MODEL_INSPECTOR_NOT_IMPLEMENTED",
        )

    def validate_artifact(self, path: Path) -> bool:
        return False
