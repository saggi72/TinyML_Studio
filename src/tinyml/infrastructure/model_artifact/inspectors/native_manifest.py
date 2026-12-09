"""Native manifest inspector (CUSTOM_MANIFEST format).

Reads a JSON manifest describing the model. Never executes model code and never
deserializes pickle.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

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

NATIVE_FORMAT_ID = "CUSTOM_MANIFEST"


class NativeManifestInspector(ModelInspector):
    """Inspects TinyML Studio native manifest files."""

    def metadata(self) -> InspectorMetadata:
        return InspectorMetadata(
            inspector_id="native_manifest",
            supported_formats=(NATIVE_FORMAT_ID,),
            supported_versions=("1",),
            dependency_status=DependencyStatus.AVAILABLE,
            supported_features=frozenset(
                {"input_schema", "output_schema", "operators", "quantization"}
            ),
            limitations=("JSON manifest only; no binary graph parsing",),
        )

    def can_inspect(self, path: Path, format_id: str) -> bool:
        return format_id == NATIVE_FORMAT_ID and path.is_file()

    def _load(self, path: Path) -> dict[str, Any]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ModelInspectionError(
                f"Cannot read native manifest: {path}",
                code="MODEL_INSPECTION_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc
        if not isinstance(data, dict):
            raise ModelInspectionError(
                "Native manifest root must be a mapping",
                code="MODEL_INSPECTION_INVALID",
            )
        return data

    def inspect(self, model_id: str, path: Path) -> InspectionResult:
        data = self._load(path)
        inputs = self.extract_input_schema(path)
        outputs = self.extract_output_schema(path)
        operators = self.extract_operators(path)
        quantization = self.extract_quantization(path)
        warnings: list[str] = []
        if not inputs:
            warnings.append("manifest declares no inputs")
        if not outputs:
            warnings.append("manifest declares no outputs")
        return InspectionResult(
            model_id=model_id,
            inspector_id="native_manifest",
            format_id=NATIVE_FORMAT_ID,
            input_schema=inputs,
            output_schema=outputs,
            operators=operators,
            dtypes=tuple(sorted({s.dtype.value for s in inputs + outputs})),
            shapes=tuple(s.shape for s in inputs + outputs),
            quantization=quantization,
            warnings=warnings,
            metadata={"manifest_keys": sorted(data.keys())},
        )

    def extract_input_schema(self, path: Path) -> tuple[ModelInputSchema, ...]:
        data = self._load(path)
        return tuple(ModelInputSchema.from_dict(s) for s in data.get("inputs", []))

    def extract_output_schema(self, path: Path) -> tuple[ModelOutputSchema, ...]:
        data = self._load(path)
        return tuple(ModelOutputSchema.from_dict(s) for s in data.get("outputs", []))

    def extract_operators(self, path: Path) -> OperatorManifest:
        data = self._load(path)
        return OperatorManifest.from_list(data.get("operators"))

    def extract_dtypes(self, path: Path) -> tuple[str, ...]:
        data = self._load(path)
        dtypes = {s.get("dtype") for s in data.get("inputs", []) + data.get("outputs", [])}
        return tuple(sorted(d for d in dtypes if d))

    def extract_shapes(self, path: Path) -> tuple[tuple[int, ...], ...]:
        data = self._load(path)
        return tuple(
            tuple(s.get("shape", [])) for s in data.get("inputs", []) + data.get("outputs", [])
        )

    def extract_quantization(self, path: Path) -> QuantizationMetadata:
        data = self._load(path)
        return QuantizationMetadata.from_dict(data.get("quantization"))

    def validate_artifact(self, path: Path) -> bool:
        try:
            self._load(path)
        except ModelInspectionError:
            return False
        return True
