"""Model artifact repository contract (implemented in the infrastructure layer)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from tinyml.domain.model_artifact.artifact import ModelArtifact, ModelVersion
from tinyml.domain.model_artifact.contracts import (
    PostprocessingContract,
    PreprocessingContract,
)
from tinyml.domain.model_artifact.deployment_contract import DeploymentContract
from tinyml.domain.model_artifact.validation import ModelValidationResult


class ModelArtifactRepository(ABC):
    """Persistence contract for model artifacts, versions and contracts."""

    # -- models -----------------------------------------------------------

    @abstractmethod
    def save_model(self, model: ModelArtifact) -> ModelArtifact: ...

    @abstractmethod
    def get_model(self, model_id: str) -> ModelArtifact: ...

    @abstractmethod
    def list_models(self, project_id: str | None = None) -> list[ModelArtifact]: ...

    @abstractmethod
    def delete_model(self, model_id: str) -> None: ...

    # -- versions ---------------------------------------------------------

    @abstractmethod
    def save_version(self, version: ModelVersion) -> ModelVersion: ...

    @abstractmethod
    def get_version(self, model_id: str, version: int) -> ModelVersion: ...

    @abstractmethod
    def list_versions(self, model_id: str) -> list[ModelVersion]: ...

    # -- contracts --------------------------------------------------------

    @abstractmethod
    def save_preprocessing_contract(
        self, contract: PreprocessingContract
    ) -> PreprocessingContract: ...

    @abstractmethod
    def get_preprocessing_contract(self, contract_id: str) -> PreprocessingContract: ...

    @abstractmethod
    def save_postprocessing_contract(
        self, contract: PostprocessingContract
    ) -> PostprocessingContract: ...

    @abstractmethod
    def get_postprocessing_contract(self, contract_id: str) -> PostprocessingContract: ...

    @abstractmethod
    def save_deployment_contract(
        self, contract: DeploymentContract
    ) -> DeploymentContract: ...

    @abstractmethod
    def get_deployment_contract(self, contract_id: str) -> DeploymentContract: ...

    @abstractmethod
    def list_deployment_contracts(self, model_id: str) -> list[DeploymentContract]: ...

    # -- validation -------------------------------------------------------

    @abstractmethod
    def save_validation_result(
        self, result: ModelValidationResult
    ) -> ModelValidationResult: ...

    @abstractmethod
    def list_validation_results(self, model_id: str) -> list[ModelValidationResult]: ...
