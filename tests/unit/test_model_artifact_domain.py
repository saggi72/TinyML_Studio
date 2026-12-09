"""Unit tests for the model artifact domain model (ADP-M02)."""

from __future__ import annotations

import pytest

from tinyml.core.exceptions import ModelArtifactError
from tinyml.domain.model_artifact import (
    BUILTIN_FORMATS,
    CompatibilityStatus,
    ContractIssue,
    DeploymentContract,
    DType,
    IssueSeverity,
    ModelArtifact,
    ModelFormat,
    ModelInputSchema,
    ModelLifecycle,
    ModelOperator,
    ModelOutputSchema,
    ModelType,
    ModelValidationResult,
    ModelVersion,
    OperationType,
    OperatorManifest,
    PostprocessingContract,
    PostprocessingOperation,
    PostprocessingType,
    PreprocessingContract,
    PreprocessingOperation,
    QuantizationMetadata,
    QuantizationType,
    SemanticType,
    SupportStatus,
    TensorQuantization,
    ValidationStatus,
    ValidationType,
    get_builtin_format,
    validate_lifecycle_transition,
)

# -- formats ------------------------------------------------------------------


def test_builtin_formats_declared_honestly() -> None:
    manifest = get_builtin_format("CUSTOM_MANIFEST")
    onnx = get_builtin_format("ONNX")
    tflite = get_builtin_format("TFLITE")

    assert manifest.support_status == SupportStatus.SUPPORTED
    assert manifest.inspection_capability is True
    assert onnx.support_status == SupportStatus.DEPENDENCY_MISSING
    assert onnx.inspection_capability is False
    assert tflite.support_status == SupportStatus.NOT_IMPLEMENTED


def test_format_requires_id() -> None:
    with pytest.raises(ValueError, match="format_id"):
        ModelFormat(format_id="", name="X", extension=".x")


def test_format_roundtrip() -> None:
    fmt = ModelFormat(format_id="X", name="X", extension=".x")

    assert ModelFormat.from_dict(fmt.to_dict()) == fmt


# -- schemas ------------------------------------------------------------------


def test_input_schema_without_batch_dimension() -> None:
    schema = ModelInputSchema(input_name="x", shape=(10,), dtype=DType.FLOAT32)

    assert schema.shape == (10,)
    assert not schema.has_dynamic_dimensions


def test_input_schema_dynamic_dimension() -> None:
    schema = ModelInputSchema(input_name="x", shape=(-1, 10), dtype=DType.FLOAT32)

    assert schema.has_dynamic_dimensions


def test_input_schema_rejects_zero_dimension() -> None:
    with pytest.raises(ValueError, match="positive or -1"):
        ModelInputSchema(input_name="x", shape=(0, 10), dtype=DType.FLOAT32)


def test_input_schema_rejects_invalid_dynamic_index() -> None:
    with pytest.raises(ValueError, match="out of range"):
        ModelInputSchema(
            input_name="x", shape=(1, 10), dtype=DType.FLOAT32, dynamic_dimensions=(5,)
        )


def test_output_schema_roundtrip() -> None:
    schema = ModelOutputSchema(
        output_name="y",
        shape=(1, 3),
        dtype=DType.FLOAT32,
        semantic_type=SemanticType.CLASS_PROBABILITIES,
    )

    assert ModelOutputSchema.from_dict(schema.to_dict()) == schema


# -- operators ----------------------------------------------------------------


def test_operator_requires_fields() -> None:
    with pytest.raises(ValueError, match="operator_id"):
        ModelOperator(operator_id="", operator_name="Conv")
    with pytest.raises(ValueError, match="operator_name"):
        ModelOperator(operator_id="op1", operator_name="")


def test_operator_manifest_roundtrip() -> None:
    manifest = OperatorManifest()
    manifest.add(
        ModelOperator(
            operator_id="op1",
            operator_name="Conv2D",
            tensor_shapes=((1, 3, 224, 224),),
            dtype=DType.FLOAT32,
        )
    )

    restored = OperatorManifest.from_list(manifest.to_list())

    assert restored.operator_names == ("Conv2D",)


# -- preprocessing ------------------------------------------------------------


def test_standardization_requires_mean_and_std() -> None:
    op = PreprocessingOperation(
        operation_id="op1", operation_type=OperationType.STANDARDIZATION
    )

    assert set(op.missing_parameters) == {"mean", "std"}


def test_standardization_with_parameters_is_complete() -> None:
    op = PreprocessingOperation(
        operation_id="op1",
        operation_type=OperationType.STANDARDIZATION,
        parameters={"mean": [0.5], "std": [0.2]},
    )

    assert op.missing_parameters == ()


def test_min_max_scaling_requires_range() -> None:
    op = PreprocessingOperation(
        operation_id="op1", operation_type=OperationType.MIN_MAX_SCALING
    )

    assert set(op.missing_parameters) == {"minimum", "maximum", "output_range"}


def test_windowing_requires_padding() -> None:
    op = PreprocessingOperation(operation_id="op1", operation_type=OperationType.WINDOWING)

    assert set(op.missing_parameters) == {"window_size", "stride", "padding"}


def test_preprocessing_contract_roundtrip() -> None:
    contract = PreprocessingContract(
        input_schema=ModelInputSchema(input_name="raw", shape=(128,), dtype=DType.FLOAT32),
        operations=[
            PreprocessingOperation(
                operation_id="op1",
                operation_type=OperationType.STANDARDIZATION,
                parameters={"mean": [0.0], "std": [1.0]},
                output_shape=(128,),
            )
        ],
        output_schema=ModelInputSchema(input_name="model_in", shape=(128,), dtype=DType.FLOAT32),
    )

    restored = PreprocessingContract.from_dict(contract.to_dict())

    assert restored.contract_id == contract.contract_id
    assert restored.ordering == ("op1",)


def test_postprocessing_contract_roundtrip() -> None:
    contract = PostprocessingContract(
        operations=[
            PostprocessingOperation(
                operation_id="pp1",
                operation_type=PostprocessingType.ARGMAX,
                parameters={"axis": -1},
            )
        ]
    )

    assert PostprocessingContract.from_dict(contract.to_dict()) == contract


# -- quantization -------------------------------------------------------------


def test_quantization_defaults_to_none() -> None:
    metadata = QuantizationMetadata()

    assert metadata.quantization_type == QuantizationType.NONE
    assert not metadata.is_quantized


def test_quantization_rejects_non_positive_scale() -> None:
    with pytest.raises(ValueError, match="input_scale"):
        QuantizationMetadata(quantization_type=QuantizationType.INT8, input_scale=0)


def test_tensor_quantization_requires_positive_scale() -> None:
    with pytest.raises(ValueError, match="scale"):
        TensorQuantization(tensor_name="t", scale=0, zero_point=0)


def test_quantization_roundtrip() -> None:
    metadata = QuantizationMetadata(
        quantization_type=QuantizationType.INT8,
        input_scale=0.0078125,
        input_zero_point=-128,
        per_channel=True,
    )

    assert QuantizationMetadata.from_dict(metadata.to_dict()) == metadata


# -- lifecycle ----------------------------------------------------------------


def test_valid_lifecycle_transitions() -> None:
    validate_lifecycle_transition(ModelLifecycle.CREATED, ModelLifecycle.INSPECTED)
    validate_lifecycle_transition(ModelLifecycle.INSPECTED, ModelLifecycle.VALIDATED)
    validate_lifecycle_transition(ModelLifecycle.VALIDATED, ModelLifecycle.DEPLOYMENT_READY)


def test_invalid_lifecycle_transition() -> None:
    with pytest.raises(ModelArtifactError, match="Invalid model lifecycle transition"):
        validate_lifecycle_transition(ModelLifecycle.CREATED, ModelLifecycle.DEPLOYMENT_READY)


def test_terminal_lifecycle_cannot_transition() -> None:
    with pytest.raises(ModelArtifactError, match="Terminal model lifecycle"):
        validate_lifecycle_transition(ModelLifecycle.ARCHIVED, ModelLifecycle.CREATED)


def test_revalidation_allowed_from_failed_state() -> None:
    validate_lifecycle_transition(ModelLifecycle.VALIDATION_FAILED, ModelLifecycle.VALIDATED)


# -- artifact -----------------------------------------------------------------


def test_model_artifact_create() -> None:
    model = ModelArtifact.create("Demo", ModelType.CLASSIFICATION, "pytorch", "ONNX")

    assert model.model_id
    assert model.lifecycle == ModelLifecycle.CREATED
    assert model.schema_version == 1


def test_model_artifact_requires_fields() -> None:
    with pytest.raises(ModelArtifactError, match="model_name"):
        ModelArtifact(
            model_id="m", model_name="", model_type=ModelType.CUSTOM,
            framework="x", artifact_format="ONNX",
        )


def test_model_artifact_roundtrip() -> None:
    model = ModelArtifact.create("Demo", ModelType.REGRESSION, "sklearn", "CLASSICAL_NATIVE")
    model.input_schema = (
        ModelInputSchema(input_name="x", shape=(10,), dtype=DType.FLOAT32),
    )

    restored = ModelArtifact.from_dict(model.to_dict())

    assert restored.model_id == model.model_id
    assert restored.input_schema[0].shape == (10,)


# -- version ------------------------------------------------------------------


def test_version_requires_positive_number() -> None:
    with pytest.raises(ModelArtifactError, match="version must be >= 1"):
        ModelVersion(
            version_id="v", model_id="m", version=0, artifact_checksum="c",
            artifact_format="ONNX", artifact_location="model.bin", artifact_size_bytes=1,
        )


def test_version_rejects_parent_not_lower() -> None:
    with pytest.raises(ModelArtifactError, match="Parent version"):
        ModelVersion(
            version_id="v", model_id="m", version=2, artifact_checksum="c",
            artifact_format="ONNX", artifact_location="model.bin", artifact_size_bytes=1,
            parent_version=2,
        )


def test_version_roundtrip() -> None:
    version = ModelVersion(
        version_id="v1", model_id="m", version=1, artifact_checksum="abc",
        artifact_format="ONNX", artifact_location="model.bin", artifact_size_bytes=100,
    )

    assert ModelVersion.from_dict(version.to_dict()) == version


# -- deployment contract ------------------------------------------------------


def test_deployment_contract_defaults_to_pending() -> None:
    contract = DeploymentContract(model_id="m", model_version=1)

    assert contract.compatibility_status == CompatibilityStatus.PENDING
    assert contract.target_id is None


def test_deployment_contract_requires_model() -> None:
    with pytest.raises(Exception, match="model_id"):
        DeploymentContract(model_id="", model_version=1)


def test_deployment_contract_roundtrip() -> None:
    contract = DeploymentContract(model_id="m", model_version=1, target_id="t")

    assert DeploymentContract.from_dict(contract.to_dict()) == contract


# -- validation ---------------------------------------------------------------


def test_validation_result_roundtrip() -> None:
    result = ModelValidationResult(
        model_id="m",
        validation_type=ValidationType.PREPROCESSING,
        status=ValidationStatus.FAILED,
        issues=[
            ContractIssue(
                error_code="X",
                severity=IssueSeverity.ERROR,
                field_path="f",
                message="m",
            )
        ],
    )

    restored = ModelValidationResult.from_dict(result.to_dict())

    assert restored.issues[0].error_code == "X"


def test_builtin_format_count() -> None:
    assert len(BUILTIN_FORMATS) >= 9
