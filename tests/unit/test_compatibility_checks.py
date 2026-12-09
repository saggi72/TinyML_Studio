"""Unit tests for each compatibility check in isolation (ADP-M03)."""

from __future__ import annotations

from tinyml.application.runtime.compatibility_evaluator import CompatibilityEvaluator
from tinyml.domain.hardware.capabilities import ExecutionMode, StorageMode
from tinyml.domain.hardware.hierarchy import TargetProfile, TargetType
from tinyml.domain.hardware.profile import VerificationStatus
from tinyml.domain.model_artifact import (
    DType,
    ModelArtifact,
    ModelInputSchema,
    ModelOperator,
    ModelOutputSchema,
    ModelType,
    OperatorManifest,
    QuantizationMetadata,
    QuantizationType,
)
from tinyml.domain.model_artifact.deployment_contract import DeploymentContract
from tinyml.domain.runtime import (
    CheckId,
    CompatibilityStatus,
    CpuFeature,
    ExecutionModel,
    ModelStorageMode,
    OperatorSupport,
    RuntimeDescriptor,
    SourceRef,
)


def _source() -> SourceRef:
    return SourceRef(source_type="doc", source_name="Test", document_version="1")


def _descriptor(**overrides) -> RuntimeDescriptor:  # noqa: ANN003
    data = {
        "runtime_id": "test",
        "display_name": "Test",
        "supported_model_formats": ("CUSTOM_MANIFEST",),
        "supported_dtypes": ("FLOAT32",),
        "operators": (),
        "supported_architectures": ("ARM Cortex-M4",),
        "execution_models": (ExecutionModel.BARE_METAL,),
        "model_storage_modes": (ModelStorageMode.EMBEDDED_MODEL,),
        "output_languages": (),
        "source": _source(),
        "verification_state": VerificationStatus.VERIFIED,
    }
    data.update(overrides)
    return RuntimeDescriptor(**data)


def _model(**overrides) -> ModelArtifact:  # noqa: ANN003
    model = ModelArtifact.create("M", ModelType.CLASSIFICATION, "pytorch", "CUSTOM_MANIFEST")
    model.input_schema = (
        ModelInputSchema(input_name="x", shape=(1, 128), dtype=DType.FLOAT32),
    )
    model.output_schema = (
        ModelOutputSchema(output_name="y", shape=(1, 3), dtype=DType.FLOAT32),
    )
    for key, value in overrides.items():
        setattr(model, key, value)
    return model


def _target(**capability_overrides) -> TargetProfile:  # noqa: ANN003
    capabilities = {
        "architecture": "ARM Cortex-M4",
        "fpu": True,
        "dsp": True,
    }
    capabilities.update(capability_overrides)
    return TargetProfile(
        target_id="t1",
        name="Target",
        target_type=TargetType.MCU,
        architecture_id="arm-cortex-m4",
        family_id="stm32f4",
        chip_id="stm32f407vg",
        effective_capabilities=capabilities,
        supported_toolchains=("arm-none-eabi-gcc",),
    )


def _evaluate(model, descriptor, target, contract=None):  # noqa: ANN001
    from tinyml.domain.runtime import CompatibilityRequest, ModelArtifactVersionRef

    request = CompatibilityRequest(
        artifact=ModelArtifactVersionRef(
            model_id=model.model_id,
            version=1,
            version_id="v1",
            artifact_format=model.artifact_format,
            artifact_checksum="abc",
        ),
        target_profile_id=target.target_id,
        runtime_id=descriptor.runtime_id,
    )
    return CompatibilityEvaluator().evaluate(request, descriptor, model, target, contract)


def _check(report, check_id: CheckId):  # noqa: ANN001
    return next(c for c in report.checks if c.check_id == check_id)


# -- 1. model format ----------------------------------------------------------


def test_model_format_supported() -> None:
    report = _evaluate(_model(), _descriptor(), _target())

    assert _check(report, CheckId.MODEL_FORMAT).status == CompatibilityStatus.SUPPORTED


def test_model_format_unsupported() -> None:
    report = _evaluate(_model(), _descriptor(supported_model_formats=("ONNX",)), _target())

    assert _check(report, CheckId.MODEL_FORMAT).status == CompatibilityStatus.UNSUPPORTED


def test_model_format_unknown_when_descriptor_empty() -> None:
    report = _evaluate(_model(), _descriptor(supported_model_formats=()), _target())

    assert _check(report, CheckId.MODEL_FORMAT).status == CompatibilityStatus.UNKNOWN


def test_model_format_not_verified_when_descriptor_unverified() -> None:
    report = _evaluate(
        _model(),
        _descriptor(verification_state=VerificationStatus.NOT_VERIFIED),
        _target(),
    )

    assert _check(report, CheckId.MODEL_FORMAT).status == CompatibilityStatus.NOT_VERIFIED


# -- 2. operator coverage -----------------------------------------------------


def test_operators_unknown_when_model_has_none() -> None:
    report = _evaluate(_model(), _descriptor(), _target())

    assert _check(report, CheckId.OPERATOR_COVERAGE).status == CompatibilityStatus.UNKNOWN


def test_operators_unknown_when_descriptor_has_no_table() -> None:
    model = _model()
    manifest = OperatorManifest()
    manifest.add(ModelOperator(operator_id="op1", operator_name="MatMul"))
    model.operator_manifest = manifest

    report = _evaluate(model, _descriptor(), _target())

    assert _check(report, CheckId.OPERATOR_COVERAGE).status == CompatibilityStatus.UNKNOWN


def test_operators_supported() -> None:
    model = _model()
    manifest = OperatorManifest()
    manifest.add(ModelOperator(operator_id="op1", operator_name="MatMul"))
    model.operator_manifest = manifest
    descriptor = _descriptor(
        operators=(
            OperatorSupport(
                operator_name="MatMul",
                supported=True,
                source=_source(),
                verification_state=VerificationStatus.VERIFIED,
            ),
        )
    )

    report = _evaluate(model, descriptor, _target())

    assert _check(report, CheckId.OPERATOR_COVERAGE).status == CompatibilityStatus.SUPPORTED


def test_operators_unsupported() -> None:
    model = _model()
    manifest = OperatorManifest()
    manifest.add(ModelOperator(operator_id="op1", operator_name="CustomOp"))
    model.operator_manifest = manifest
    descriptor = _descriptor(
        operators=(
            OperatorSupport(
                operator_name="CustomOp",
                supported=False,
                source=_source(),
                verification_state=VerificationStatus.VERIFIED,
            ),
        )
    )

    report = _evaluate(model, descriptor, _target())

    assert _check(report, CheckId.OPERATOR_COVERAGE).status == CompatibilityStatus.UNSUPPORTED


def test_operators_not_verified() -> None:
    model = _model()
    manifest = OperatorManifest()
    manifest.add(ModelOperator(operator_id="op1", operator_name="MatMul"))
    model.operator_manifest = manifest
    descriptor = _descriptor(
        operators=(
            OperatorSupport(
                operator_name="MatMul",
                supported=True,
                source=_source(),
                verification_state=VerificationStatus.NOT_VERIFIED,
            ),
        )
    )

    report = _evaluate(model, descriptor, _target())

    assert _check(report, CheckId.OPERATOR_COVERAGE).status == CompatibilityStatus.NOT_VERIFIED


# -- 3. dtype / quantization --------------------------------------------------


def test_dtype_supported() -> None:
    report = _evaluate(_model(), _descriptor(), _target())

    assert _check(report, CheckId.DTYPE_QUANTIZATION).status == CompatibilityStatus.SUPPORTED


def test_dtype_unsupported() -> None:
    report = _evaluate(_model(), _descriptor(supported_dtypes=("INT8",)), _target())

    assert _check(report, CheckId.DTYPE_QUANTIZATION).status == CompatibilityStatus.UNSUPPORTED


def test_quantization_scheme_unsupported() -> None:
    model = _model()
    model.quantization_metadata = QuantizationMetadata(
        quantization_type=QuantizationType.INT8,
        input_scale=0.1,
        input_zero_point=0,
    )
    descriptor = _descriptor(supported_quantization=("FLOAT16",))

    report = _evaluate(model, descriptor, _target())

    assert _check(report, CheckId.DTYPE_QUANTIZATION).status == CompatibilityStatus.UNSUPPORTED


def test_quantization_unknown_when_descriptor_empty() -> None:
    model = _model()
    model.quantization_metadata = QuantizationMetadata(
        quantization_type=QuantizationType.INT8,
        input_scale=0.1,
        input_zero_point=0,
    )

    report = _evaluate(model, _descriptor(supported_quantization=()), _target())

    assert _check(report, CheckId.DTYPE_QUANTIZATION).status == CompatibilityStatus.UNKNOWN


# -- 4. architecture / features -----------------------------------------------


def test_architecture_supported() -> None:
    report = _evaluate(_model(), _descriptor(), _target())

    assert _check(report, CheckId.ARCHITECTURE_FEATURES).status == CompatibilityStatus.SUPPORTED


def test_architecture_unsupported() -> None:
    report = _evaluate(_model(), _descriptor(supported_architectures=("Xtensa LX7",)), _target())

    assert _check(report, CheckId.ARCHITECTURE_FEATURES).status == CompatibilityStatus.UNSUPPORTED


def test_architecture_unknown_when_target_unknown() -> None:
    target = _target(architecture=None)

    report = _evaluate(_model(), _descriptor(), target)

    assert _check(report, CheckId.ARCHITECTURE_FEATURES).status == CompatibilityStatus.UNKNOWN


def test_required_cpu_feature_missing() -> None:
    descriptor = _descriptor(required_cpu_features=(CpuFeature.FPU,))
    target = _target(fpu=False)

    report = _evaluate(_model(), descriptor, target)

    assert _check(report, CheckId.ARCHITECTURE_FEATURES).status == CompatibilityStatus.UNSUPPORTED


def test_required_cpu_feature_unknown() -> None:
    descriptor = _descriptor(required_cpu_features=(CpuFeature.DSP,))
    target = _target(dsp=None)

    report = _evaluate(_model(), descriptor, target)

    assert _check(report, CheckId.ARCHITECTURE_FEATURES).status == CompatibilityStatus.UNKNOWN


# -- 5. toolchain -------------------------------------------------------------


def test_toolchain_supported() -> None:
    descriptor = _descriptor(required_toolchain_capabilities=("arm-none-eabi-gcc",))

    report = _evaluate(_model(), descriptor, _target())

    assert _check(report, CheckId.TOOLCHAIN).status == CompatibilityStatus.SUPPORTED


def test_toolchain_missing() -> None:
    descriptor = _descriptor(required_toolchain_capabilities=("xtensa-esp32s3-elf-gcc",))

    report = _evaluate(_model(), descriptor, _target())

    assert _check(report, CheckId.TOOLCHAIN).status == CompatibilityStatus.UNSUPPORTED


def test_toolchain_unknown_when_target_has_none() -> None:
    target = _target()
    target.supported_toolchains = ()
    descriptor = _descriptor(required_toolchain_capabilities=("gcc",))

    report = _evaluate(_model(), descriptor, target)

    assert _check(report, CheckId.TOOLCHAIN).status == CompatibilityStatus.UNKNOWN


# -- 6. execution model -------------------------------------------------------


def test_execution_model_unknown_without_contract() -> None:
    report = _evaluate(_model(), _descriptor(), _target())

    assert _check(report, CheckId.EXECUTION_MODEL).status == CompatibilityStatus.UNKNOWN


def test_execution_model_supported() -> None:
    contract = DeploymentContract(
        model_id="m", model_version=1, execution_mode=ExecutionMode.BARE_METAL
    )

    report = _evaluate(_model(), _descriptor(), _target(), contract)

    assert _check(report, CheckId.EXECUTION_MODEL).status == CompatibilityStatus.SUPPORTED


def test_execution_model_unsupported() -> None:
    contract = DeploymentContract(
        model_id="m", model_version=1, execution_mode=ExecutionMode.FREERTOS
    )

    report = _evaluate(_model(), _descriptor(), _target(), contract)

    assert _check(report, CheckId.EXECUTION_MODEL).status == CompatibilityStatus.UNSUPPORTED


# -- 7. storage mode ----------------------------------------------------------


def test_storage_mode_unknown_without_contract() -> None:
    report = _evaluate(_model(), _descriptor(), _target())

    assert _check(report, CheckId.STORAGE_MODE).status == CompatibilityStatus.UNKNOWN


def test_storage_mode_supported() -> None:
    contract = DeploymentContract(
        model_id="m", model_version=1, model_storage_mode=StorageMode.EMBEDDED_MODEL
    )

    report = _evaluate(_model(), _descriptor(), _target(), contract)

    assert _check(report, CheckId.STORAGE_MODE).status == CompatibilityStatus.SUPPORTED


def test_storage_mode_unsupported() -> None:
    contract = DeploymentContract(
        model_id="m", model_version=1, model_storage_mode=StorageMode.SD_CARD
    )
    descriptor = _descriptor(model_storage_modes=(ModelStorageMode.EMBEDDED_MODEL,))

    report = _evaluate(_model(), descriptor, _target(), contract)

    assert _check(report, CheckId.STORAGE_MODE).status == CompatibilityStatus.UNSUPPORTED


# -- 8. resource precheck -----------------------------------------------------


def test_resource_precheck_unknown_without_estimate() -> None:
    report = _evaluate(_model(), _descriptor(), _target())

    assert _check(report, CheckId.RESOURCE_PRECHECK).status == CompatibilityStatus.UNKNOWN


def test_resource_precheck_supported() -> None:
    model = _model()
    model.resource_metadata = {"estimated_ram_bytes": 1000}
    target = _target()
    target.effective_resources = {"application_ram_budget_bytes": 2000}

    report = _evaluate(model, _descriptor(), target)

    assert _check(report, CheckId.RESOURCE_PRECHECK).status == CompatibilityStatus.SUPPORTED


def test_resource_precheck_unsupported() -> None:
    model = _model()
    model.resource_metadata = {"estimated_ram_bytes": 5000}
    target = _target()
    target.effective_resources = {"application_ram_budget_bytes": 2000}

    report = _evaluate(model, _descriptor(), target)

    assert _check(report, CheckId.RESOURCE_PRECHECK).status == CompatibilityStatus.UNSUPPORTED


# -- 9. installation ----------------------------------------------------------


def test_installation_informational() -> None:
    from tinyml.domain.runtime import RuntimeInstallationStatus

    report = _evaluate(_model(), _descriptor(), _target())

    check = _check(report, CheckId.INSTALLATION)
    assert check.details["installation_status"] == RuntimeInstallationStatus.UNKNOWN.value
