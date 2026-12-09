"""Unit tests for runtime descriptors and registry (ADP-M03)."""

from __future__ import annotations

import pytest

from tinyml.adapters.runtime.native_c import NativeCAdapter
from tinyml.adapters.runtime.tflite_micro import TfliteMicroAdapter
from tinyml.core.exceptions import RuntimeErrorBase
from tinyml.domain.hardware.profile import VerificationStatus
from tinyml.domain.runtime import (
    CpuFeature,
    ExecutionModel,
    ModelStorageMode,
    OperatorSupport,
    OutputLanguage,
    RuntimeAdapterRegistry,
    RuntimeDescriptor,
    SourceRef,
)


def _source() -> SourceRef:
    return SourceRef(source_type="documentation", source_name="Test doc", document_version="1")


def _descriptor(**overrides) -> RuntimeDescriptor:  # noqa: ANN003
    data = {
        "runtime_id": "test-runtime",
        "display_name": "Test Runtime",
        "supported_model_formats": ("CUSTOM_MANIFEST",),
        "supported_dtypes": ("FLOAT32",),
        "operators": (),
        "supported_architectures": ("ARM Cortex-M4",),
        "execution_models": (ExecutionModel.BARE_METAL,),
        "model_storage_modes": (ModelStorageMode.EMBEDDED_MODEL,),
        "output_languages": (OutputLanguage.C99,),
        "source": _source(),
        "verification_state": VerificationStatus.VERIFIED,
    }
    data.update(overrides)
    return RuntimeDescriptor(**data)


# -- descriptor ---------------------------------------------------------------


def test_descriptor_defaults() -> None:
    descriptor = _descriptor()

    assert descriptor.descriptor_schema_version == 1
    assert descriptor.operator_coverage == VerificationStatus.UNKNOWN


def test_descriptor_requires_runtime_id() -> None:
    with pytest.raises(RuntimeErrorBase, match="runtime_id"):
        _descriptor(runtime_id="")


def test_descriptor_requires_display_name() -> None:
    with pytest.raises(RuntimeErrorBase, match="display_name"):
        _descriptor(display_name="")


def test_descriptor_rejects_unsupported_schema_version() -> None:
    with pytest.raises(RuntimeErrorBase, match="Unsupported descriptor schema version"):
        _descriptor(descriptor_schema_version=99)


def test_descriptor_roundtrip() -> None:
    descriptor = _descriptor(
        operators=(
            OperatorSupport(
                operator_name="Conv2D",
                supported=True,
                source=_source(),
                verification_state=VerificationStatus.VERIFIED,
            ),
        ),
        required_cpu_features=(CpuFeature.FPU,),
    )

    restored = RuntimeDescriptor.from_dict(descriptor.to_dict())

    assert restored.runtime_id == descriptor.runtime_id
    assert restored.operators[0].operator_name == "Conv2D"
    assert restored.required_cpu_features == (CpuFeature.FPU,)


def test_descriptor_rejects_unknown_keys() -> None:
    data = _descriptor().to_dict()
    data["mystery_key"] = "value"

    with pytest.raises(RuntimeErrorBase, match="Unknown descriptor keys"):
        RuntimeDescriptor.from_dict(data)


def test_descriptor_rejects_invalid_enum() -> None:
    data = _descriptor().to_dict()
    data["execution_models"] = ["BOGUS"]

    with pytest.raises(ValueError):
        RuntimeDescriptor.from_dict(data)


def test_descriptor_missing_required_field() -> None:
    with pytest.raises(KeyError):
        RuntimeDescriptor.from_dict({"display_name": "X"})


def test_operator_support_requires_name() -> None:
    with pytest.raises(RuntimeErrorBase, match="operator_name"):
        OperatorSupport(operator_name="")


def test_source_ref_requires_fields() -> None:
    with pytest.raises(RuntimeErrorBase, match="source_type"):
        SourceRef(source_type="", source_name="x")
    with pytest.raises(RuntimeErrorBase, match="source_name"):
        SourceRef(source_type="doc", source_name="")


# -- registry -----------------------------------------------------------------


def test_registry_register_and_get() -> None:
    registry = RuntimeAdapterRegistry()
    registry.register(TfliteMicroAdapter())

    assert registry.get("tflite-micro").descriptor().runtime_id == "tflite-micro"
    assert len(registry) == 1


def test_registry_duplicate_rejected() -> None:
    registry = RuntimeAdapterRegistry()
    registry.register(TfliteMicroAdapter())

    with pytest.raises(RuntimeErrorBase, match="Duplicate runtime adapter"):
        registry.register(TfliteMicroAdapter())


def test_registry_unknown_runtime() -> None:
    registry = RuntimeAdapterRegistry()

    with pytest.raises(RuntimeErrorBase, match="Unknown runtime adapter"):
        registry.get("missing")


def test_registry_empty() -> None:
    registry = RuntimeAdapterRegistry()

    assert registry.list_descriptors() == []
    assert len(registry) == 0


def test_registry_unregister() -> None:
    registry = RuntimeAdapterRegistry()
    registry.register(NativeCAdapter())

    registry.unregister("native-c")

    assert not registry.has("native-c")


def test_registry_list_sorted() -> None:
    registry = RuntimeAdapterRegistry()
    registry.register(TfliteMicroAdapter())
    registry.register(NativeCAdapter())

    assert [d.runtime_id for d in registry.list_descriptors()] == ["native-c", "tflite-micro"]


# -- reference adapters -------------------------------------------------------


def test_tflite_descriptor_is_honest() -> None:
    descriptor = TfliteMicroAdapter().descriptor()

    assert descriptor.operator_coverage == VerificationStatus.UNKNOWN
    assert descriptor.operators == ()
    assert descriptor.verification_state == VerificationStatus.NOT_VERIFIED
    assert descriptor.source is not None


def test_native_c_descriptor_is_honest() -> None:
    descriptor = NativeCAdapter().descriptor()

    assert descriptor.operator_coverage == VerificationStatus.UNKNOWN
    assert descriptor.operators == ()
    assert descriptor.verification_state == VerificationStatus.NOT_VERIFIED


def test_convert_returns_not_implemented() -> None:
    from tinyml.domain.runtime import ConversionRequest, ModelArtifactVersionRef
    from tinyml.domain.runtime.status import CompatibilityStatus

    artifact = ModelArtifactVersionRef(
        model_id="m",
        version=1,
        version_id="v1",
        artifact_format="CUSTOM_MANIFEST",
        artifact_checksum="abc",
    )
    result = TfliteMicroAdapter().convert(ConversionRequest(artifact=artifact))

    assert result.status == CompatibilityStatus.NOT_IMPLEMENTED


def test_integration_spec_returns_not_implemented() -> None:
    from tinyml.domain.runtime import IntegrationRequest, ModelArtifactVersionRef
    from tinyml.domain.runtime.status import CompatibilityStatus

    artifact = ModelArtifactVersionRef(
        model_id="m",
        version=1,
        version_id="v1",
        artifact_format="CUSTOM_MANIFEST",
        artifact_checksum="abc",
    )
    spec = NativeCAdapter().integration_code_spec(IntegrationRequest(artifact=artifact))

    assert spec.status == CompatibilityStatus.NOT_IMPLEMENTED


def test_estimate_resources_never_claims_measured() -> None:
    from tinyml.domain.runtime import ModelArtifactVersionRef

    artifact = ModelArtifactVersionRef(
        model_id="m",
        version=1,
        version_id="v1",
        artifact_format="CUSTOM_MANIFEST",
        artifact_checksum="abc",
    )
    estimate = TfliteMicroAdapter().estimate_resources(artifact)

    assert estimate.method not in ("MEASURED", "STATIC_ANALYSIS")


def test_resource_estimate_rejects_measured_method() -> None:
    from tinyml.domain.runtime import ResourceEstimate
    from tinyml.domain.runtime.status import CompatibilityStatus

    with pytest.raises(ValueError, match="MEASURED"):
        ResourceEstimate(status=CompatibilityStatus.SUPPORTED, method="MEASURED")


# -- ADP-M03.1 C3: no unsourced claims ---------------------------------------


def test_tflite_descriptor_has_no_unsourced_quantization() -> None:
    """FLOAT16/INT16/UINT8 quantization must not be claimed without a versioned source."""
    descriptor = TfliteMicroAdapter().descriptor()

    assert "FLOAT16" not in descriptor.supported_quantization
    assert "INT16" not in descriptor.supported_quantization
    assert "UINT8" not in descriptor.supported_quantization


def test_tflite_descriptor_has_no_unsourced_storage_or_execution() -> None:
    """EXTERNAL_MODEL and FREERTOS must not be claimed without a versioned source."""
    descriptor = TfliteMicroAdapter().descriptor()

    assert ModelStorageMode.EXTERNAL_MODEL not in descriptor.model_storage_modes
    assert ExecutionModel.FREERTOS not in descriptor.execution_models


def test_tflite_descriptor_has_no_unsourced_architectures() -> None:
    """Architecture list must be empty when no versioned source is cited."""
    descriptor = TfliteMicroAdapter().descriptor()

    assert descriptor.supported_architectures == ()


def test_tflite_descriptor_source_notes_explain_removals() -> None:
    descriptor = TfliteMicroAdapter().descriptor()

    assert descriptor.source is not None
    assert "ADP-M03.1" in descriptor.source.notes
