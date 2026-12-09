"""Unit tests for contract validation (ADP-M02)."""

from __future__ import annotations

from tinyml.application.model_artifact.contract_validator import ContractValidator
from tinyml.domain.model_artifact import (
    CompatibilityStatus,
    DeploymentContract,
    DType,
    ModelInputSchema,
    ModelOutputSchema,
    OperationType,
    PostprocessingContract,
    PostprocessingOperation,
    PostprocessingType,
    PreprocessingContract,
    PreprocessingOperation,
    QuantizationMetadata,
    QuantizationType,
    ValidationStatus,
)


def _model_input(shape=(1, 128), dtype=DType.FLOAT32) -> tuple[ModelInputSchema, ...]:
    return (ModelInputSchema(input_name="x", shape=shape, dtype=dtype),)


def _model_output(shape=(1, 3)) -> tuple[ModelOutputSchema, ...]:
    return (ModelOutputSchema(output_name="y", shape=shape, dtype=DType.FLOAT32),)


# -- preprocessing ------------------------------------------------------------


def test_preprocessing_passes_when_aligned() -> None:
    contract = PreprocessingContract(
        input_schema=ModelInputSchema(input_name="raw", shape=(1, 128), dtype=DType.FLOAT32),
        operations=[
            PreprocessingOperation(
                operation_id="op1",
                operation_type=OperationType.STANDARDIZATION,
                parameters={"mean": [0.0], "std": [1.0]},
                input_shape=(1, 128),
                output_shape=(1, 128),
                dtype=DType.FLOAT32,
            )
        ],
        output_schema=ModelInputSchema(
            input_name="model_in", shape=(1, 128), dtype=DType.FLOAT32
        ),
    )

    result = ContractValidator().validate_preprocessing(_model_input(), contract)

    assert result.status == ValidationStatus.PASSED


def test_preprocessing_shape_mismatch_with_model_input() -> None:
    contract = PreprocessingContract(
        operations=[
            PreprocessingOperation(
                operation_id="op1",
                operation_type=OperationType.RESHAPING,
                parameters={"target_shape": [1, 64]},
                output_shape=(1, 64),
            )
        ],
        output_schema=ModelInputSchema(
            input_name="model_in", shape=(1, 64), dtype=DType.FLOAT32
        ),
    )

    result = ContractValidator().validate_preprocessing(_model_input(), contract)

    assert result.status == ValidationStatus.FAILED
    assert any(i.error_code == "PREPROCESSING_MODEL_INPUT_SHAPE_MISMATCH" for i in result.issues)


def test_preprocessing_dtype_mismatch_requires_explicit_quantization() -> None:
    contract = PreprocessingContract(
        operations=[
            PreprocessingOperation(
                operation_id="op1",
                operation_type=OperationType.STANDARDIZATION,
                parameters={"mean": [0.0], "std": [1.0]},
                output_shape=(1, 128),
                dtype=DType.FLOAT32,
            )
        ],
        output_schema=ModelInputSchema(
            input_name="model_in", shape=(1, 128), dtype=DType.FLOAT32
        ),
    )

    result = ContractValidator().validate_preprocessing(
        _model_input(dtype=DType.INT8), contract
    )

    assert result.status == ValidationStatus.FAILED
    assert any(i.error_code == "PREPROCESSING_MODEL_INPUT_DTYPE_MISMATCH" for i in result.issues)


def test_preprocessing_missing_parameters() -> None:
    contract = PreprocessingContract(
        operations=[
            PreprocessingOperation(
                operation_id="op1", operation_type=OperationType.STANDARDIZATION
            )
        ]
    )

    result = ContractValidator().validate_preprocessing(_model_input(), contract)

    assert result.status == ValidationStatus.FAILED
    assert any(i.error_code == "PREPROCESSING_PARAMETER_MISSING" for i in result.issues)


def test_preprocessing_shape_chain_mismatch() -> None:
    contract = PreprocessingContract(
        input_schema=ModelInputSchema(input_name="raw", shape=(1, 128), dtype=DType.FLOAT32),
        operations=[
            PreprocessingOperation(
                operation_id="op1",
                operation_type=OperationType.RESHAPING,
                parameters={"target_shape": [1, 64]},
                input_shape=(1, 128),
                output_shape=(1, 64),
            ),
            PreprocessingOperation(
                operation_id="op2",
                operation_type=OperationType.RESHAPING,
                parameters={"target_shape": [1, 32]},
                input_shape=(1, 99),  # wrong: previous stage produces (1, 64)
                output_shape=(1, 32),
            ),
        ],
    )

    result = ContractValidator().validate_preprocessing(_model_input(), contract)

    assert any(i.error_code == "PREPROCESSING_SHAPE_CHAIN_MISMATCH" for i in result.issues)


# -- quantization -------------------------------------------------------------


def test_quantization_missing_parameters_for_int8_input() -> None:
    result = ContractValidator().validate_quantization(
        _model_input(dtype=DType.INT8),
        QuantizationMetadata(quantization_type=QuantizationType.INT8),
    )

    assert result.status == ValidationStatus.FAILED
    assert any(i.error_code == "QUANTIZATION_PARAMETERS_MISSING" for i in result.issues)


def test_quantization_complete_for_int8_input() -> None:
    result = ContractValidator().validate_quantization(
        _model_input(dtype=DType.INT8),
        QuantizationMetadata(
            quantization_type=QuantizationType.INT8,
            input_scale=0.0078125,
            input_zero_point=-128,
        ),
    )

    assert result.status == ValidationStatus.PASSED


def test_quantization_declared_but_float_input_warns() -> None:
    result = ContractValidator().validate_quantization(
        _model_input(dtype=DType.FLOAT32),
        QuantizationMetadata(quantization_type=QuantizationType.INT8),
    )

    assert result.status == ValidationStatus.PASSED  # warning only
    assert any(i.error_code == "QUANTIZATION_DTYPE_MISMATCH" for i in result.issues)


# -- postprocessing -----------------------------------------------------------


def test_postprocessing_shape_mismatch() -> None:
    contract = PostprocessingContract(
        output_schema=ModelOutputSchema(output_name="y", shape=(1, 5), dtype=DType.FLOAT32),
        operations=[
            PostprocessingOperation(
                operation_id="pp1", operation_type=PostprocessingType.ARGMAX
            )
        ],
    )

    result = ContractValidator().validate_postprocessing(_model_output(), contract)

    assert result.status == ValidationStatus.FAILED


# -- deployment contract ------------------------------------------------------


def test_deployment_contract_pending_is_valid() -> None:
    contract = DeploymentContract(model_id="m", model_version=1)

    result = ContractValidator().validate_deployment_contract(
        contract, _model_input(), _model_output()
    )

    assert result.status == ValidationStatus.PASSED


def test_deployment_contract_compatible_claim_warns() -> None:
    contract = DeploymentContract(
        model_id="m",
        model_version=1,
        compatibility_status=CompatibilityStatus.COMPATIBLE,
    )

    result = ContractValidator().validate_deployment_contract(
        contract, _model_input(), _model_output()
    )

    assert any(i.error_code == "COMPATIBILITY_NOT_COMPUTED" for i in result.issues)


def test_deployment_contract_input_shape_mismatch() -> None:
    contract = DeploymentContract(
        model_id="m",
        model_version=1,
        input_schema=(ModelInputSchema(input_name="x", shape=(1, 64), dtype=DType.FLOAT32),),
    )

    result = ContractValidator().validate_deployment_contract(
        contract, _model_input(), _model_output()
    )

    assert result.status == ValidationStatus.FAILED


# -- compare ------------------------------------------------------------------


def test_compare_contracts() -> None:
    left = PreprocessingContract(
        operations=[
            PreprocessingOperation(
                operation_id="op1",
                operation_type=OperationType.STANDARDIZATION,
                parameters={"mean": [0.0], "std": [1.0]},
            )
        ]
    )
    right = PreprocessingContract(
        operations=[
            PreprocessingOperation(
                operation_id="op1",
                operation_type=OperationType.STANDARDIZATION,
                parameters={"mean": [1.0], "std": [2.0]},
            )
        ]
    )

    diff = ContractValidator().compare_contracts(left, right)

    assert diff["same_operations"] is False
