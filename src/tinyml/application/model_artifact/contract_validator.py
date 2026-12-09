"""Contract validation: input/output schemas, preprocessing, quantization, deployment."""

from __future__ import annotations

from typing import Any

from tinyml.domain.model_artifact.contracts import (
    PostprocessingContract,
    PreprocessingContract,
)
from tinyml.domain.model_artifact.deployment_contract import (
    CompatibilityStatus,
    DeploymentContract,
)
from tinyml.domain.model_artifact.quantization import QuantizationMetadata
from tinyml.domain.model_artifact.schemas import DType, ModelInputSchema, ModelOutputSchema
from tinyml.domain.model_artifact.validation import (
    ContractIssue,
    IssueSeverity,
    ModelValidationResult,
    ValidationStatus,
    ValidationType,
)


class ContractValidator:
    """Validates model contracts. Never converts dtypes or shapes silently."""

    # -- preprocessing ----------------------------------------------------

    def validate_preprocessing(
        self,
        model_inputs: tuple[ModelInputSchema, ...],
        contract: PreprocessingContract,
    ) -> ModelValidationResult:
        issues: list[ContractIssue] = []

        # Parameter completeness.
        for op in contract.operations:
            missing = op.missing_parameters
            if missing:
                issues.append(
                    ContractIssue(
                        error_code="PREPROCESSING_PARAMETER_MISSING",
                        severity=IssueSeverity.ERROR,
                        field_path=f"operations.{op.operation_id}.parameters",
                        message=(
                            f"Operation {op.operation_type.value} is missing required "
                            f"parameters: {', '.join(missing)}"
                        ),
                        expected=list(missing),
                        actual=sorted(op.parameters.keys()),
                        suggested_resolution="Provide the missing parameters",
                    )
                )

        # Shape chain: contract input -> first op -> ... -> contract output -> model input.
        if contract.input_schema is not None and contract.operations:
            current_shape = contract.input_schema.shape
            current_dtype = contract.input_schema.dtype
            for op in contract.operations:
                if op.input_shape and op.input_shape != current_shape:
                    issues.append(
                        ContractIssue(
                            error_code="PREPROCESSING_SHAPE_CHAIN_MISMATCH",
                            severity=IssueSeverity.ERROR,
                            field_path=f"operations.{op.operation_id}.input_shape",
                            message=(
                                f"Operation {op.operation_id} expects {op.input_shape} "
                                f"but previous stage produces {current_shape}"
                            ),
                            expected=list(current_shape),
                            actual=list(op.input_shape),
                        )
                    )
                if op.output_shape:
                    current_shape = op.output_shape
                if op.dtype is not None:
                    current_dtype = op.dtype

            if contract.output_schema is not None:
                if contract.output_schema.shape != current_shape:
                    issues.append(
                        ContractIssue(
                            error_code="PREPROCESSING_OUTPUT_SHAPE_MISMATCH",
                            severity=IssueSeverity.ERROR,
                            field_path="output_schema.shape",
                            message=(
                                f"Contract output {contract.output_schema.shape} does not "
                                f"match final stage output {current_shape}"
                            ),
                            expected=list(current_shape),
                            actual=list(contract.output_schema.shape),
                        )
                    )
                if contract.output_schema.dtype != current_dtype:
                    issues.append(
                        ContractIssue(
                            error_code="PREPROCESSING_OUTPUT_DTYPE_MISMATCH",
                            severity=IssueSeverity.ERROR,
                            field_path="output_schema.dtype",
                            message=(
                                f"Contract output dtype {contract.output_schema.dtype.value} "
                                f"does not match final stage dtype {current_dtype.value}"
                            ),
                            expected=current_dtype.value,
                            actual=contract.output_schema.dtype.value,
                        )
                    )

        # Contract output must match the model input it feeds.
        if contract.output_schema is not None and model_inputs:
            model_input = model_inputs[0]
            if contract.output_schema.shape != model_input.shape:
                issues.append(
                    ContractIssue(
                        error_code="PREPROCESSING_MODEL_INPUT_SHAPE_MISMATCH",
                        severity=IssueSeverity.ERROR,
                        field_path="output_schema.shape",
                        message=(
                            f"Preprocessing produces {contract.output_schema.shape} but model "
                            f"expects {model_input.shape}"
                        ),
                        expected=list(model_input.shape),
                        actual=list(contract.output_schema.shape),
                        suggested_resolution="Align preprocessing output with model input",
                    )
                )
            if contract.output_schema.dtype != model_input.dtype:
                issues.append(
                    ContractIssue(
                        error_code="PREPROCESSING_MODEL_INPUT_DTYPE_MISMATCH",
                        severity=IssueSeverity.ERROR,
                        field_path="output_schema.dtype",
                        message=(
                            f"Preprocessing produces {contract.output_schema.dtype.value} but "
                            f"model expects {model_input.dtype.value}"
                        ),
                        expected=model_input.dtype.value,
                        actual=contract.output_schema.dtype.value,
                        suggested_resolution=(
                            "Add an explicit quantization stage or change the model input dtype"
                        ),
                    )
                )

        status = (
            ValidationStatus.FAILED
            if any(i.severity in (IssueSeverity.CRITICAL, IssueSeverity.ERROR) for i in issues)
            else ValidationStatus.PASSED
        )
        return ModelValidationResult(
            model_id=contract.contract_id,
            validation_type=ValidationType.PREPROCESSING,
            status=status,
            issues=issues,
            errors=[i.message for i in issues],
        )

    # -- quantization -----------------------------------------------------

    def validate_quantization(
        self,
        model_inputs: tuple[ModelInputSchema, ...],
        quantization: QuantizationMetadata,
    ) -> ModelValidationResult:
        issues: list[ContractIssue] = []
        if quantization.is_quantized and model_inputs:
            model_input = model_inputs[0]
            quantized_dtypes = {DType.INT8, DType.UINT8, DType.INT16}
            if model_input.dtype in quantized_dtypes:
                if quantization.input_scale is None or quantization.input_zero_point is None:
                    issues.append(
                        ContractIssue(
                            error_code="QUANTIZATION_PARAMETERS_MISSING",
                            severity=IssueSeverity.ERROR,
                            field_path="quantization.input_scale",
                            message=(
                                f"Model input is {model_input.dtype.value} but quantization "
                                f"input scale/zero_point are missing"
                            ),
                            suggested_resolution="Provide calibration parameters",
                        )
                    )
            elif model_input.dtype in (DType.FLOAT32, DType.FLOAT16):
                issues.append(
                    ContractIssue(
                        error_code="QUANTIZATION_DTYPE_MISMATCH",
                        severity=IssueSeverity.WARNING,
                        field_path="quantization.quantization_type",
                        message=(
                            f"Quantization is declared as {quantization.quantization_type.value} "
                            f"but model input dtype is {model_input.dtype.value}"
                        ),
                    )
                )
        status = (
            ValidationStatus.FAILED
            if any(i.severity in (IssueSeverity.CRITICAL, IssueSeverity.ERROR) for i in issues)
            else ValidationStatus.PASSED
        )
        return ModelValidationResult(
            model_id="quantization",
            validation_type=ValidationType.FORMAT,
            status=status,
            issues=issues,
            errors=[i.message for i in issues],
        )

    # -- postprocessing ---------------------------------------------------

    def validate_postprocessing(
        self,
        model_outputs: tuple[ModelOutputSchema, ...],
        contract: PostprocessingContract,
    ) -> ModelValidationResult:
        issues: list[ContractIssue] = []
        if contract.output_schema is not None and model_outputs:
            model_output = model_outputs[0]
            if contract.output_schema.shape != model_output.shape:
                issues.append(
                    ContractIssue(
                        error_code="POSTPROCESSING_SHAPE_MISMATCH",
                        severity=IssueSeverity.ERROR,
                        field_path="output_schema.shape",
                        message=(
                            f"Postprocessing expects {contract.output_schema.shape} but model "
                            f"produces {model_output.shape}"
                        ),
                        expected=list(model_output.shape),
                        actual=list(contract.output_schema.shape),
                    )
                )
        status = (
            ValidationStatus.FAILED
            if any(i.severity in (IssueSeverity.CRITICAL, IssueSeverity.ERROR) for i in issues)
            else ValidationStatus.PASSED
        )
        return ModelValidationResult(
            model_id=contract.contract_id,
            validation_type=ValidationType.OUTPUT_SCHEMA,
            status=status,
            issues=issues,
            errors=[i.message for i in issues],
        )

    # -- deployment contract ----------------------------------------------

    def validate_deployment_contract(
        self,
        contract: DeploymentContract,
        model_inputs: tuple[ModelInputSchema, ...],
        model_outputs: tuple[ModelOutputSchema, ...],
    ) -> ModelValidationResult:
        issues: list[ContractIssue] = []

        if (
            contract.input_schema
            and model_inputs
            and contract.input_schema[0].shape != model_inputs[0].shape
        ):
            issues.append(
                ContractIssue(
                    error_code="CONTRACT_INPUT_SHAPE_MISMATCH",
                    severity=IssueSeverity.ERROR,
                    field_path="input_schema",
                    message="Contract input shape does not match model input",
                    expected=list(model_inputs[0].shape),
                    actual=list(contract.input_schema[0].shape),
                )
            )
        if (
            contract.output_schema
            and model_outputs
            and contract.output_schema[0].shape != model_outputs[0].shape
        ):
            issues.append(
                    ContractIssue(
                        error_code="CONTRACT_OUTPUT_SHAPE_MISMATCH",
                        severity=IssueSeverity.ERROR,
                        field_path="output_schema",
                        message="Contract output shape does not match model output",
                        expected=list(model_outputs[0].shape),
                        actual=list(contract.output_schema[0].shape),
                    )
                )

        # Compatibility is never computed here: it stays PENDING/NOT_VERIFIED.
        if contract.compatibility_status in (
            CompatibilityStatus.COMPATIBLE,
            CompatibilityStatus.COMPATIBLE_WITH_WARNINGS,
        ):
            issues.append(
                ContractIssue(
                    error_code="COMPATIBILITY_NOT_COMPUTED",
                    severity=IssueSeverity.WARNING,
                    field_path="compatibility_status",
                    message=(
                        "Compatibility status is set but ADP-M02 does not compute "
                        "compatibility; it must remain PENDING or NOT_VERIFIED"
                    ),
                    suggested_resolution="Reset to PENDING until ADP-M03 analysis runs",
                )
            )

        status = (
            ValidationStatus.FAILED
            if any(i.severity in (IssueSeverity.CRITICAL, IssueSeverity.ERROR) for i in issues)
            else ValidationStatus.PASSED
        )
        return ModelValidationResult(
            model_id=contract.model_id,
            validation_type=ValidationType.DEPLOYMENT_CONTRACT,
            status=status,
            issues=issues,
            errors=[i.message for i in issues],
        )

    # -- helpers ----------------------------------------------------------

    @staticmethod
    def compare_contracts(
        left: PreprocessingContract, right: PreprocessingContract
    ) -> dict[str, Any]:
        """Return a structural diff between two preprocessing contracts."""
        left_ops = [(o.operation_type.value, o.parameters) for o in left.operations]
        right_ops = [(o.operation_type.value, o.parameters) for o in right.operations]
        return {
            "same_operations": left_ops == right_ops,
            "left_operation_count": len(left_ops),
            "right_operation_count": len(right_ops),
            "left_checksum": left.checksum,
            "right_checksum": right.checksum,
        }
