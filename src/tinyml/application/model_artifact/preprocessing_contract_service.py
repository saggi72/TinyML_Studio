"""Preprocessing and postprocessing contract services (ADP-M02)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tinyml.application.model_artifact.contract_validator import ContractValidator
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.domain.model_artifact.contracts import (
    PostprocessingContract,
    PreprocessingContract,
)
from tinyml.domain.model_artifact.repository import ModelArtifactRepository
from tinyml.domain.model_artifact.validation import ModelValidationResult


class PreprocessingContractService:
    """Creates, validates, compares and exports preprocessing contracts."""

    def __init__(
        self,
        repository: ModelArtifactRepository,
        validator: ContractValidator,
        event_bus: EventBus,
    ) -> None:
        self._repository = repository
        self._validator = validator
        self._event_bus = event_bus

    def create_contract(self, contract: PreprocessingContract) -> PreprocessingContract:
        self._repository.save_preprocessing_contract(contract)
        self._event_bus.emit(
            EventType.MODEL_CONTRACT_CREATED,
            {"contract_id": contract.contract_id, "kind": "preprocessing"},
            source="preprocessing_contract_service",
        )
        return contract

    def get_contract(self, contract_id: str) -> PreprocessingContract:
        return self._repository.get_preprocessing_contract(contract_id)

    def validate_contract(
        self, contract: PreprocessingContract, model_inputs: tuple = ()
    ) -> ModelValidationResult:
        result = self._validator.validate_preprocessing(model_inputs, contract)
        self._event_bus.emit(
            EventType.MODEL_CONTRACT_VALIDATED,
            {
                "contract_id": contract.contract_id,
                "kind": "preprocessing",
                "status": result.status.value,
            },
            source="preprocessing_contract_service",
        )
        return result

    def compare_contracts(
        self, left: PreprocessingContract, right: PreprocessingContract
    ) -> dict[str, Any]:
        return self._validator.compare_contracts(left, right)

    def export_contract(self, contract: PreprocessingContract, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(contract.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


class PostprocessingContractService:
    """Creates, validates and exports postprocessing contracts."""

    def __init__(
        self,
        repository: ModelArtifactRepository,
        validator: ContractValidator,
        event_bus: EventBus,
    ) -> None:
        self._repository = repository
        self._validator = validator
        self._event_bus = event_bus

    def create_contract(self, contract: PostprocessingContract) -> PostprocessingContract:
        self._repository.save_postprocessing_contract(contract)
        self._event_bus.emit(
            EventType.MODEL_CONTRACT_CREATED,
            {"contract_id": contract.contract_id, "kind": "postprocessing"},
            source="postprocessing_contract_service",
        )
        return contract

    def get_contract(self, contract_id: str) -> PostprocessingContract:
        return self._repository.get_postprocessing_contract(contract_id)

    def validate_contract(
        self, contract: PostprocessingContract, model_outputs: tuple = ()
    ) -> ModelValidationResult:
        result = self._validator.validate_postprocessing(model_outputs, contract)
        self._event_bus.emit(
            EventType.MODEL_CONTRACT_VALIDATED,
            {
                "contract_id": contract.contract_id,
                "kind": "postprocessing",
                "status": result.status.value,
            },
            source="postprocessing_contract_service",
        )
        return result

    def export_contract(self, contract: PostprocessingContract, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(contract.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
