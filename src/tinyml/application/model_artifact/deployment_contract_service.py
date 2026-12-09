"""Deployment contract service (ADP-M02).

ADP-M02 never computes compatibility and never performs conversion. A contract starts
PENDING and stays that way until a later milestone runs real analysis.
"""

from __future__ import annotations

import json
from pathlib import Path

from tinyml.application.model_artifact.contract_validator import ContractValidator
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import ModelContractError
from tinyml.domain.model_artifact.deployment_contract import (
    CompatibilityStatus,
    DeploymentContract,
)
from tinyml.domain.model_artifact.repository import ModelArtifactRepository
from tinyml.domain.model_artifact.validation import ModelValidationResult


class DeploymentContractService:
    """Creates, validates, updates and exports deployment contracts."""

    def __init__(
        self,
        repository: ModelArtifactRepository,
        validator: ContractValidator,
        event_bus: EventBus,
    ) -> None:
        self._repository = repository
        self._validator = validator
        self._event_bus = event_bus

    def create_contract(
        self,
        model_id: str,
        model_version: int,
        *,
        target_id: str | None = None,
        runtime_id: str | None = None,
        **kwargs,
    ) -> DeploymentContract:
        """Create a contract. Compatibility always starts PENDING."""
        model = self._repository.get_model(model_id)
        self._repository.get_version(model_id, model_version)  # existence check

        contract = DeploymentContract(
            model_id=model_id,
            model_version=model_version,
            target_id=target_id,
            runtime_id=runtime_id,
            input_schema=model.input_schema,
            output_schema=model.output_schema,
            operator_manifest=model.operator_manifest,
            quantization_metadata=model.quantization_metadata,
            compatibility_status=CompatibilityStatus.PENDING,
            **kwargs,
        )
        self._repository.save_deployment_contract(contract)
        self._event_bus.emit(
            EventType.MODEL_CONTRACT_CREATED,
            {
                "contract_id": contract.contract_id,
                "kind": "deployment",
                "model_id": model_id,
                "model_version": model_version,
            },
            source="deployment_contract_service",
        )
        return contract

    def get_contract(self, contract_id: str) -> DeploymentContract:
        return self._repository.get_deployment_contract(contract_id)

    def list_contracts(self, model_id: str) -> list[DeploymentContract]:
        return self._repository.list_deployment_contracts(model_id)

    def validate_contract(self, contract_id: str) -> ModelValidationResult:
        contract = self._repository.get_deployment_contract(contract_id)
        model = self._repository.get_model(contract.model_id)
        result = self._validator.validate_deployment_contract(
            contract, model.input_schema, model.output_schema
        )
        self._event_bus.emit(
            EventType.MODEL_CONTRACT_VALIDATED,
            {
                "contract_id": contract_id,
                "kind": "deployment",
                "status": result.status.value,
            },
            source="deployment_contract_service",
        )
        return result

    def update_contract(
        self,
        contract_id: str,
        *,
        target_id: str | None = None,
        runtime_id: str | None = None,
        execution_mode=None,  # noqa: ANN001
        model_storage_mode=None,  # noqa: ANN001
        memory_constraints: dict | None = None,
    ) -> DeploymentContract:
        contract = self._repository.get_deployment_contract(contract_id)
        if target_id is not None:
            contract.target_id = target_id
        if runtime_id is not None:
            contract.runtime_id = runtime_id
        if execution_mode is not None:
            contract.execution_mode = execution_mode
        if model_storage_mode is not None:
            contract.model_storage_mode = model_storage_mode
        if memory_constraints is not None:
            contract.memory_constraints = memory_constraints
        # Changing the target invalidates any previous compatibility verdict.
        contract.compatibility_status = CompatibilityStatus.PENDING
        self._repository.save_deployment_contract(contract)
        return contract

    def set_compatibility_status(
        self, contract_id: str, status: CompatibilityStatus
    ) -> DeploymentContract:
        """Set compatibility explicitly. Only a real analysis may set COMPATIBLE."""
        contract = self._repository.get_deployment_contract(contract_id)
        if status in (
            CompatibilityStatus.COMPATIBLE,
            CompatibilityStatus.COMPATIBLE_WITH_WARNINGS,
        ):
            raise ModelContractError(
                "ADP-M02 does not compute compatibility; COMPATIBLE cannot be set here",
                code="MODEL_COMPATIBILITY_NOT_COMPUTED",
                context={"contract_id": contract_id, "requested": status.value},
            )
        contract.compatibility_status = status
        self._repository.save_deployment_contract(contract)
        return contract

    def export_contract(self, contract: DeploymentContract, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(contract.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
