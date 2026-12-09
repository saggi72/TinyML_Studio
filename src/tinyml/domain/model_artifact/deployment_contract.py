"""Deployment contract: the agreement between Model Studio and Embedded Deployment."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import ModelContractError
from tinyml.domain.hardware.capabilities import ExecutionMode, StorageMode
from tinyml.domain.model_artifact.contracts import (
    PostprocessingContract,
    PreprocessingContract,
)
from tinyml.domain.model_artifact.operators import OperatorManifest
from tinyml.domain.model_artifact.quantization import QuantizationMetadata
from tinyml.domain.model_artifact.schemas import ModelInputSchema, ModelOutputSchema


def _utc_now() -> datetime:
    return datetime.now(UTC)


class CompatibilityStatus(StrEnum):
    """Compatibility of a model with a deployment target.

    ADP-M02 never computes compatibility: the default is PENDING or NOT_VERIFIED.
    """

    PENDING = "PENDING"
    COMPATIBLE = "COMPATIBLE"
    COMPATIBLE_WITH_WARNINGS = "COMPATIBLE_WITH_WARNINGS"
    INCOMPATIBLE = "INCOMPATIBLE"
    NOT_VERIFIED = "NOT_VERIFIED"


@dataclass
class DeploymentContract:
    """Contract describing how a model version is deployed.

    ``target_id`` and ``runtime_id`` may be unset; ADP-M02 does not perform runtime
    selection and never assumes compatibility.
    """

    model_id: str
    model_version: int
    contract_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    contract_version: int = 1
    target_id: str | None = None
    runtime_id: str | None = None
    input_schema: tuple[ModelInputSchema, ...] = ()
    output_schema: tuple[ModelOutputSchema, ...] = ()
    preprocessing_contract: PreprocessingContract | None = None
    postprocessing_contract: PostprocessingContract | None = None
    execution_mode: ExecutionMode | None = None
    model_storage_mode: StorageMode | None = None
    memory_constraints: dict[str, Any] = field(default_factory=dict)
    operator_manifest: OperatorManifest = field(default_factory=OperatorManifest)
    quantization_metadata: QuantizationMetadata = field(
        default_factory=QuantizationMetadata
    )
    validation_requirements: tuple[str, ...] = ()
    compatibility_status: CompatibilityStatus = CompatibilityStatus.PENDING
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.model_id, str) or not self.model_id.strip():
            raise ModelContractError(
                "Deployment contract requires a non-empty model_id",
                code="MODEL_CONTRACT_INVALID",
            )
        if self.model_version < 1:
            raise ModelContractError(
                "Deployment contract model_version must be >= 1",
                code="MODEL_CONTRACT_INVALID",
            )
        if self.contract_version < 1:
            raise ModelContractError(
                "Deployment contract contract_version must be >= 1",
                code="MODEL_CONTRACT_INVALID",
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_id": self.contract_id,
            "contract_version": self.contract_version,
            "model_id": self.model_id,
            "model_version": self.model_version,
            "target_id": self.target_id,
            "runtime_id": self.runtime_id,
            "input_schema": [s.to_dict() for s in self.input_schema],
            "output_schema": [s.to_dict() for s in self.output_schema],
            "preprocessing_contract": (
                self.preprocessing_contract.to_dict() if self.preprocessing_contract else None
            ),
            "postprocessing_contract": (
                self.postprocessing_contract.to_dict() if self.postprocessing_contract else None
            ),
            "execution_mode": self.execution_mode.value if self.execution_mode else None,
            "model_storage_mode": (
                self.model_storage_mode.value if self.model_storage_mode else None
            ),
            "memory_constraints": self.memory_constraints,
            "operator_manifest": self.operator_manifest.to_list(),
            "quantization_metadata": self.quantization_metadata.to_dict(),
            "validation_requirements": list(self.validation_requirements),
            "compatibility_status": self.compatibility_status.value,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DeploymentContract:
        execution_mode = data.get("execution_mode")
        storage_mode = data.get("model_storage_mode")
        return cls(
            contract_id=data["contract_id"],
            contract_version=int(data.get("contract_version", 1)),
            model_id=data["model_id"],
            model_version=int(data["model_version"]),
            target_id=data.get("target_id"),
            runtime_id=data.get("runtime_id"),
            input_schema=tuple(
                ModelInputSchema.from_dict(s) for s in data.get("input_schema", [])
            ),
            output_schema=tuple(
                ModelOutputSchema.from_dict(s) for s in data.get("output_schema", [])
            ),
            preprocessing_contract=(
                PreprocessingContract.from_dict(data["preprocessing_contract"])
                if data.get("preprocessing_contract")
                else None
            ),
            postprocessing_contract=(
                PostprocessingContract.from_dict(data["postprocessing_contract"])
                if data.get("postprocessing_contract")
                else None
            ),
            execution_mode=ExecutionMode(execution_mode) if execution_mode else None,
            model_storage_mode=StorageMode(storage_mode) if storage_mode else None,
            memory_constraints=data.get("memory_constraints", {}),
            operator_manifest=OperatorManifest.from_list(data.get("operator_manifest")),
            quantization_metadata=QuantizationMetadata.from_dict(
                data.get("quantization_metadata")
            ),
            validation_requirements=tuple(data.get("validation_requirements", [])),
            compatibility_status=CompatibilityStatus(
                data.get("compatibility_status", CompatibilityStatus.PENDING.value)
            ),
            created_at=datetime.fromisoformat(data["created_at"]),
        )
