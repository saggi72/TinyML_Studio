"""Compatibility evaluator: deterministic check pipeline (ADP-M03).

Every check is capability-based. No chip-name conditionals exist anywhere in this module.
Unknown values propagate as UNKNOWN; they are never upgraded to SUPPORTED.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from tinyml.domain.hardware.hierarchy import TargetProfile
from tinyml.domain.hardware.profile import VerificationStatus
from tinyml.domain.model_artifact.artifact import ModelArtifact
from tinyml.domain.model_artifact.deployment_contract import DeploymentContract
from tinyml.domain.runtime.compatibility import (
    CompatibilityCheckResult,
    CompatibilityReport,
    CompatibilityRequest,
    aggregate_status,
)
from tinyml.domain.runtime.descriptor import (
    ExecutionModel,
    ModelStorageMode,
    RuntimeDescriptor,
)
from tinyml.domain.runtime.status import CheckId, CompatibilityStatus, RuntimeInstallationStatus


def _profile_hash(profile: TargetProfile) -> str:
    """Deterministic hash of a resolved target profile."""
    payload = json.dumps(profile.to_dict(), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class CompatibilityEvaluator:
    """Runs the nine compatibility checks and aggregates the verdict."""

    def __init__(self, capability_service: Any = None) -> None:
        self._capability_service = capability_service

    # -- public API -------------------------------------------------------

    def evaluate(
        self,
        request: CompatibilityRequest,
        descriptor: RuntimeDescriptor,
        model: ModelArtifact,
        target: TargetProfile,
        contract: DeploymentContract | None = None,
        installation_status: RuntimeInstallationStatus = RuntimeInstallationStatus.UNKNOWN,
    ) -> CompatibilityReport:
        """Run every check and return an aggregated report."""
        checks = (
            self._check_model_format(model, descriptor),
            self._check_operators(model, descriptor),
            self._check_dtype_quantization(model, descriptor),
            self._check_architecture_features(target, descriptor),
            self._check_toolchain(target, descriptor),
            self._check_execution_model(contract, descriptor),
            self._check_storage_mode(contract, descriptor),
            self._check_resources(model, target, contract),
            self._check_installation(installation_status),
        )
        return CompatibilityReport(
            request=request,
            runtime_descriptor_version=descriptor.descriptor_schema_version,
            checks=checks,
            overall_status=aggregate_status(checks),
            target_profile_hash=_profile_hash(target),
        )

    # -- checks -----------------------------------------------------------

    @staticmethod
    def _check_model_format(
        model: ModelArtifact, descriptor: RuntimeDescriptor
    ) -> CompatibilityCheckResult:
        supported = descriptor.supported_model_formats
        if not supported:
            return CompatibilityCheckResult(
                check_id=CheckId.MODEL_FORMAT,
                status=CompatibilityStatus.UNKNOWN,
                reason="runtime descriptor declares no supported model formats",
            )
        if model.artifact_format in supported:
            status = (
                CompatibilityStatus.SUPPORTED
                if descriptor.verification_state == VerificationStatus.VERIFIED
                else CompatibilityStatus.NOT_VERIFIED
            )
            return CompatibilityCheckResult(
                check_id=CheckId.MODEL_FORMAT,
                status=status,
                reason=f"format {model.artifact_format} is declared supported",
                evidence=(f"descriptor:{descriptor.runtime_id}",),
            )
        return CompatibilityCheckResult(
            check_id=CheckId.MODEL_FORMAT,
            status=CompatibilityStatus.UNSUPPORTED,
            reason=f"format {model.artifact_format} is not in {list(supported)}",
        )

    @staticmethod
    def _check_operators(
        model: ModelArtifact, descriptor: RuntimeDescriptor
    ) -> CompatibilityCheckResult:
        operators = model.operator_manifest.operators
        if not operators:
            return CompatibilityCheckResult(
                check_id=CheckId.OPERATOR_COVERAGE,
                status=CompatibilityStatus.UNKNOWN,
                reason="model declares no operators (not inspected or graph-less model)",
            )
        if not descriptor.operators:
            return CompatibilityCheckResult(
                check_id=CheckId.OPERATOR_COVERAGE,
                status=CompatibilityStatus.UNKNOWN,
                reason="runtime descriptor declares no operator table",
            )

        unsupported: list[str] = []
        unknown: list[str] = []
        not_verified: list[str] = []
        for operator in operators:
            support = descriptor.operator(operator.operator_name)
            if support is None or support.supported is None:
                unknown.append(operator.operator_name)
            elif support.supported is False:
                unsupported.append(operator.operator_name)
            elif support.verification_state != VerificationStatus.VERIFIED:
                not_verified.append(operator.operator_name)

        if unsupported:
            return CompatibilityCheckResult(
                check_id=CheckId.OPERATOR_COVERAGE,
                status=CompatibilityStatus.UNSUPPORTED,
                reason=f"unsupported operators: {', '.join(sorted(set(unsupported)))}",
                details={"unsupported": sorted(set(unsupported))},
            )
        if unknown:
            return CompatibilityCheckResult(
                check_id=CheckId.OPERATOR_COVERAGE,
                status=CompatibilityStatus.UNKNOWN,
                reason=f"operators with unknown support: {', '.join(sorted(set(unknown)))}",
                details={"unknown": sorted(set(unknown))},
            )
        if not_verified:
            return CompatibilityCheckResult(
                check_id=CheckId.OPERATOR_COVERAGE,
                status=CompatibilityStatus.NOT_VERIFIED,
                reason=(
                    f"operators declared but not verified: "
                    f"{', '.join(sorted(set(not_verified)))}"
                ),
            )
        return CompatibilityCheckResult(
            check_id=CheckId.OPERATOR_COVERAGE,
            status=CompatibilityStatus.SUPPORTED,
            reason="all operators supported by verified data",
        )

    @staticmethod
    def _check_dtype_quantization(
        model: ModelArtifact, descriptor: RuntimeDescriptor
    ) -> CompatibilityCheckResult:
        dtypes = {s.dtype.value for s in model.input_schema + model.output_schema}
        if not dtypes:
            return CompatibilityCheckResult(
                check_id=CheckId.DTYPE_QUANTIZATION,
                status=CompatibilityStatus.UNKNOWN,
                reason="model declares no tensor schemas",
            )
        if not descriptor.supported_dtypes:
            return CompatibilityCheckResult(
                check_id=CheckId.DTYPE_QUANTIZATION,
                status=CompatibilityStatus.UNKNOWN,
                reason="runtime descriptor declares no supported dtypes",
            )
        missing = dtypes - set(descriptor.supported_dtypes)
        if missing:
            return CompatibilityCheckResult(
                check_id=CheckId.DTYPE_QUANTIZATION,
                status=CompatibilityStatus.UNSUPPORTED,
                reason=f"unsupported dtypes: {', '.join(sorted(missing))}",
                details={"missing": sorted(missing)},
            )

        quantization = model.quantization_metadata
        if quantization.is_quantized:
            scheme = quantization.quantization_type.value
            if not descriptor.supported_quantization:
                return CompatibilityCheckResult(
                    check_id=CheckId.DTYPE_QUANTIZATION,
                    status=CompatibilityStatus.UNKNOWN,
                    reason=f"model is quantized ({scheme}) but runtime declares no schemes",
                )
            if scheme not in descriptor.supported_quantization:
                return CompatibilityCheckResult(
                    check_id=CheckId.DTYPE_QUANTIZATION,
                    status=CompatibilityStatus.UNSUPPORTED,
                    reason=f"quantization scheme {scheme} is not supported",
                )
        return CompatibilityCheckResult(
            check_id=CheckId.DTYPE_QUANTIZATION,
            status=CompatibilityStatus.SUPPORTED,
            reason="dtypes and quantization are supported",
        )

    @staticmethod
    def _check_architecture_features(
        target: TargetProfile, descriptor: RuntimeDescriptor
    ) -> CompatibilityCheckResult:
        capabilities = target.effective_capabilities
        architecture = capabilities.get("architecture")
        if architecture is None:
            return CompatibilityCheckResult(
                check_id=CheckId.ARCHITECTURE_FEATURES,
                status=CompatibilityStatus.UNKNOWN,
                reason="target architecture is unknown",
            )
        if not descriptor.supported_architectures:
            return CompatibilityCheckResult(
                check_id=CheckId.ARCHITECTURE_FEATURES,
                status=CompatibilityStatus.UNKNOWN,
                reason="runtime descriptor declares no supported architectures",
            )
        if architecture not in descriptor.supported_architectures:
            return CompatibilityCheckResult(
                check_id=CheckId.ARCHITECTURE_FEATURES,
                status=CompatibilityStatus.UNSUPPORTED,
                reason=f"architecture {architecture!r} is not supported",
                details={
                    "target": architecture,
                    "supported": list(descriptor.supported_architectures),
                },
            )

        # CPU features are capability-based, never chip names.
        for feature in descriptor.required_cpu_features:
            key = feature.value.lower()
            value = capabilities.get(key)
            if value is None:
                return CompatibilityCheckResult(
                    check_id=CheckId.ARCHITECTURE_FEATURES,
                    status=CompatibilityStatus.UNKNOWN,
                    reason=f"required CPU feature {feature.value} is unknown for the target",
                )
            if value is False:
                return CompatibilityCheckResult(
                    check_id=CheckId.ARCHITECTURE_FEATURES,
                    status=CompatibilityStatus.UNSUPPORTED,
                    reason=f"target lacks required CPU feature {feature.value}",
                )
        return CompatibilityCheckResult(
            check_id=CheckId.ARCHITECTURE_FEATURES,
            status=CompatibilityStatus.SUPPORTED,
            reason="architecture and CPU features are supported",
        )

    @staticmethod
    def _check_toolchain(
        target: TargetProfile, descriptor: RuntimeDescriptor
    ) -> CompatibilityCheckResult:
        required = descriptor.required_toolchain_capabilities
        if not required:
            return CompatibilityCheckResult(
                check_id=CheckId.TOOLCHAIN,
                status=CompatibilityStatus.SUPPORTED,
                reason="runtime declares no toolchain requirements",
            )
        available = set(target.supported_toolchains)
        if not available:
            return CompatibilityCheckResult(
                check_id=CheckId.TOOLCHAIN,
                status=CompatibilityStatus.UNKNOWN,
                reason="target declares no toolchains",
            )
        missing = [t for t in required if t not in available]
        if missing:
            return CompatibilityCheckResult(
                check_id=CheckId.TOOLCHAIN,
                status=CompatibilityStatus.UNSUPPORTED,
                reason=f"missing toolchains: {', '.join(missing)}",
            )
        return CompatibilityCheckResult(
            check_id=CheckId.TOOLCHAIN,
            status=CompatibilityStatus.SUPPORTED,
            reason="toolchain requirements satisfied",
        )

    @staticmethod
    def _check_execution_model(
        contract: DeploymentContract | None, descriptor: RuntimeDescriptor
    ) -> CompatibilityCheckResult:
        if contract is None or contract.execution_mode is None:
            return CompatibilityCheckResult(
                check_id=CheckId.EXECUTION_MODEL,
                status=CompatibilityStatus.UNKNOWN,
                reason="deployment contract does not specify an execution mode",
            )
        if not descriptor.execution_models:
            return CompatibilityCheckResult(
                check_id=CheckId.EXECUTION_MODEL,
                status=CompatibilityStatus.UNKNOWN,
                reason="runtime descriptor declares no execution models",
            )
        requested = ExecutionModel(contract.execution_mode.value)
        if requested not in descriptor.execution_models:
            return CompatibilityCheckResult(
                check_id=CheckId.EXECUTION_MODEL,
                status=CompatibilityStatus.UNSUPPORTED,
                reason=f"execution model {requested.value} is not supported",
            )
        return CompatibilityCheckResult(
            check_id=CheckId.EXECUTION_MODEL,
            status=CompatibilityStatus.SUPPORTED,
            reason=f"execution model {requested.value} is supported",
        )

    @staticmethod
    def _check_storage_mode(
        contract: DeploymentContract | None, descriptor: RuntimeDescriptor
    ) -> CompatibilityCheckResult:
        if contract is None or contract.model_storage_mode is None:
            return CompatibilityCheckResult(
                check_id=CheckId.STORAGE_MODE,
                status=CompatibilityStatus.UNKNOWN,
                reason="deployment contract does not specify a storage mode",
            )
        if not descriptor.model_storage_modes:
            return CompatibilityCheckResult(
                check_id=CheckId.STORAGE_MODE,
                status=CompatibilityStatus.UNKNOWN,
                reason="runtime descriptor declares no storage modes",
            )
        try:
            requested = ModelStorageMode(contract.model_storage_mode.value)
        except ValueError:
            # The contract asks for a storage mode the runtime vocabulary cannot express.
            return CompatibilityCheckResult(
                check_id=CheckId.STORAGE_MODE,
                status=CompatibilityStatus.UNSUPPORTED,
                reason=(
                    f"storage mode {contract.model_storage_mode.value} is not a runtime "
                    f"storage mode"
                ),
                details={"requested": contract.model_storage_mode.value},
            )
        if requested not in descriptor.model_storage_modes:
            return CompatibilityCheckResult(
                check_id=CheckId.STORAGE_MODE,
                status=CompatibilityStatus.UNSUPPORTED,
                reason=f"storage mode {requested.value} is not supported",
            )
        return CompatibilityCheckResult(
            check_id=CheckId.STORAGE_MODE,
            status=CompatibilityStatus.SUPPORTED,
            reason=f"storage mode {requested.value} is supported",
        )

    @staticmethod
    def _check_resources(
        model: ModelArtifact,
        target: TargetProfile,
        contract: DeploymentContract | None,
    ) -> CompatibilityCheckResult:
        """Only runs when an ESTIMATED value and an application budget both exist."""
        budget = None
        if contract is not None:
            budget = contract.memory_constraints.get("application_ram_budget_bytes")
        if budget is None:
            budget = target.effective_resources.get("application_ram_budget_bytes")
        estimate = model.resource_metadata.get("estimated_ram_bytes")
        if budget is None or estimate is None:
            return CompatibilityCheckResult(
                check_id=CheckId.RESOURCE_PRECHECK,
                status=CompatibilityStatus.UNKNOWN,
                reason="no ESTIMATED resource value and/or application budget available",
            )
        if estimate > budget:
            return CompatibilityCheckResult(
                check_id=CheckId.RESOURCE_PRECHECK,
                status=CompatibilityStatus.UNSUPPORTED,
                reason=f"estimated RAM {estimate} exceeds budget {budget}",
            )
        return CompatibilityCheckResult(
            check_id=CheckId.RESOURCE_PRECHECK,
            status=CompatibilityStatus.SUPPORTED,
            reason=f"estimated RAM {estimate} fits budget {budget}",
        )

    @staticmethod
    def _check_installation(
        status: RuntimeInstallationStatus,
    ) -> CompatibilityCheckResult:
        """Informational only: a not-installed runtime can still be evaluated."""
        return CompatibilityCheckResult(
            check_id=CheckId.INSTALLATION,
            status=CompatibilityStatus.UNKNOWN
            if status == RuntimeInstallationStatus.UNKNOWN
            else CompatibilityStatus.SUPPORTED,
            reason=f"runtime installation status: {status.value}",
            details={"installation_status": status.value},
        )
