"""TFLite Micro (LiteRT for Microcontrollers) reference adapter.

Operator support is left empty and marked UNKNOWN because no authoritative operator list
is bundled with this build. Conversion and code generation are NOT_IMPLEMENTED.
"""

from __future__ import annotations

from typing import Any

from tinyml.adapters.runtime.detection import detect_python_package
from tinyml.domain.hardware.profile import VerificationStatus
from tinyml.domain.model_artifact.inspector import (
    InspectionResult,
    ModelInspectorRegistry,
)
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
from tinyml.domain.runtime.descriptor import (
    ExecutionModel,
    ModelStorageMode,
    OutputLanguage,
    RuntimeConfigSchema,
    RuntimeDescriptor,
    SourceRef,
)
from tinyml.domain.runtime.status import CompatibilityStatus

TFLITE_MICRO_RUNTIME_ID = "tflite-micro"


class TfliteMicroAdapter(RuntimeAdapter):
    """Reference adapter for TFLite Micro."""

    def __init__(self, inspector_registry: ModelInspectorRegistry | None = None) -> None:
        self._inspector_registry = inspector_registry

    def descriptor(self) -> RuntimeDescriptor:
        return RuntimeDescriptor(
            runtime_id=TFLITE_MICRO_RUNTIME_ID,
            display_name="TensorFlow Lite Micro (LiteRT for Microcontrollers)",
            runtime_version_range=">=2.0",
            supported_model_formats=("TFLITE", "TFLITE_MICRO"),
            # ADP-M03.1 C3: only claims backed by the cited documentation are kept.
            # FLOAT16/INT16/UINT8 quantization and EXTERNAL_MODEL/FREERTOS are removed
            # until a versioned source is cited.
            supported_dtypes=("FLOAT32", "INT8"),
            supported_quantization=("NONE", "INT8"),
            operators=(),
            operator_coverage=VerificationStatus.UNKNOWN,
            supported_architectures=(),
            required_cpu_features=(),
            execution_models=(ExecutionModel.BARE_METAL,),
            model_storage_modes=(ModelStorageMode.EMBEDDED_MODEL,),
            output_languages=(OutputLanguage.C99, OutputLanguage.C11, OutputLanguage.CPP17),
            required_toolchain_capabilities=(),
            python_packages=("tflite_micro",),
            external_tools=(),
            licensing_notes="Apache-2.0 (TensorFlow project)",
            source=SourceRef(
                source_type="documentation",
                source_name="TensorFlow Lite Micro documentation",
                source_url="https://ai.google.dev/edge/litert/microcontrollers/overview",
                notes=(
                    "Operator list, FLOAT16/INT16/UINT8 quantization, EXTERNAL_MODEL and "
                    "FREERTOS support are not cited with a document version; removed or "
                    "marked UNKNOWN (ADP-M03.1 C3)"
                ),
            ),
            verification_state=VerificationStatus.NOT_VERIFIED,
            config_schema=RuntimeConfigSchema(keys=("arena_size_bytes", "num_threads")),
        )

    def detect_installation(self, ctx: DetectionContext) -> RuntimeInstallationRecord:
        return detect_python_package(TFLITE_MICRO_RUNTIME_ID, "tflite_micro")

    def inspect_model(self, artifact: ModelArtifactVersionRef) -> InspectionResult:
        if self._inspector_registry is None:
            raise RuntimeError("TFLite Micro adapter requires an inspector registry")
        inspector = self._inspector_registry.resolve(artifact.artifact_format)
        if artifact.artifact_path is None:
            raise RuntimeError("Artifact path is required for inspection")
        return inspector.inspect(artifact.model_id, artifact.artifact_path)

    def evaluate_compatibility(self, request: Any) -> Any:
        raise RuntimeError(
            "Use CompatibilityEvaluator; adapters do not evaluate directly in ADP-M03"
        )

    def estimate_resources(self, request: Any) -> ResourceEstimate:
        return ResourceEstimate(
            status=CompatibilityStatus.NOT_IMPLEMENTED,
            method="NOT_IMPLEMENTED",
            notes="Resource estimation arrives in a later milestone",
        )

    def runtime_config_schema(self) -> RuntimeConfigSchema:
        return self.descriptor().config_schema

    def convert(self, request: ConversionRequest) -> ConversionResult:
        return ConversionResult(
            status=CompatibilityStatus.NOT_IMPLEMENTED,
            message="Model conversion is not implemented in ADP-M03",
        )

    def integration_code_spec(self, request: IntegrationRequest) -> IntegrationSpec:
        return IntegrationSpec(
            status=CompatibilityStatus.NOT_IMPLEMENTED,
            message="Integration code generation is not implemented in ADP-M03",
        )
