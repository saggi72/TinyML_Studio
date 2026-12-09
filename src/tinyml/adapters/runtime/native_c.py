"""Native C reference adapter (TinyML Studio's own future generator).

The descriptor declares intent only. All operator support is NOT_IMPLEMENTED until ADP-M06
implements the generator.
"""

from __future__ import annotations

from typing import Any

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
from tinyml.domain.runtime.status import CompatibilityStatus, RuntimeInstallationStatus

NATIVE_C_RUNTIME_ID = "native-c"


class NativeCAdapter(RuntimeAdapter):
    """Reference adapter for TinyML Studio's native C generator (future)."""

    def __init__(self, inspector_registry: ModelInspectorRegistry | None = None) -> None:
        self._inspector_registry = inspector_registry

    def descriptor(self) -> RuntimeDescriptor:
        return RuntimeDescriptor(
            runtime_id=NATIVE_C_RUNTIME_ID,
            display_name="TinyML Studio Native C Generator",
            runtime_version_range="planned",
            supported_model_formats=("CUSTOM_MANIFEST", "NATIVE_C"),
            supported_dtypes=("FLOAT32", "INT8"),
            supported_quantization=("NONE", "INT8"),
            operators=(),
            operator_coverage=VerificationStatus.UNKNOWN,
            supported_architectures=(),
            required_cpu_features=(),
            execution_models=(ExecutionModel.BARE_METAL, ExecutionModel.FREERTOS),
            model_storage_modes=(ModelStorageMode.EMBEDDED_MODEL,),
            output_languages=(OutputLanguage.C99, OutputLanguage.C11),
            required_toolchain_capabilities=(),
            python_packages=(),
            external_tools=(),
            licensing_notes="Generated code is owned by the user",
            source=SourceRef(
                source_type="design_document",
                source_name="TinyML Studio ADP-M06 plan",
                notes="Generator not implemented; operator support NOT_IMPLEMENTED",
            ),
            verification_state=VerificationStatus.NOT_VERIFIED,
            config_schema=RuntimeConfigSchema(keys=("static_allocation",)),
        )

    def detect_installation(self, ctx: DetectionContext) -> RuntimeInstallationRecord:
        return RuntimeInstallationRecord(
            runtime_id=NATIVE_C_RUNTIME_ID,
            status=RuntimeInstallationStatus.AVAILABLE,
            method="builtin",
            evidence="native generator is part of TinyML Studio (not yet implemented)",
        )

    def inspect_model(self, artifact: ModelArtifactVersionRef) -> InspectionResult:
        if self._inspector_registry is None:
            raise RuntimeError("Native C adapter requires an inspector registry")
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
            message="Native C generation is not implemented in ADP-M03",
        )

    def integration_code_spec(self, request: IntegrationRequest) -> IntegrationSpec:
        return IntegrationSpec(
            status=CompatibilityStatus.NOT_IMPLEMENTED,
            message="Integration code generation is not implemented in ADP-M03",
        )
