"""SQLite model artifact repository (ADP-M02)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy import select

from tinyml.core.exceptions import ModelArtifactError
from tinyml.domain.model_artifact.artifact import ModelArtifact, ModelVersion
from tinyml.domain.model_artifact.contracts import (
    PostprocessingContract,
    PreprocessingContract,
)
from tinyml.domain.model_artifact.deployment_contract import DeploymentContract
from tinyml.domain.model_artifact.repository import ModelArtifactRepository
from tinyml.domain.model_artifact.validation import ModelValidationResult
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.models import (
    DeploymentContractRecord,
    ModelArtifactRecord,
    ModelValidationRecord,
    ModelVersionRecord,
    PostprocessingContractRecord,
    PreprocessingContractRecord,
)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class SqliteModelArtifactRepository(ModelArtifactRepository):
    """Model artifact repository backed by the application SQLite database."""

    def __init__(self, database: Database) -> None:
        self._database = database

    # -- models -----------------------------------------------------------

    def save_model(self, model: ModelArtifact) -> ModelArtifact:
        model.updated_at = datetime.now(UTC)
        with self._database.session() as session:
            record = session.get(ModelArtifactRecord, model.model_id)
            payload = json.dumps(model.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    ModelArtifactRecord(
                        model_id=model.model_id,
                        model_name=model.model_name,
                        model_type=model.model_type.value,
                        framework=model.framework,
                        artifact_format=model.artifact_format,
                        lifecycle=model.lifecycle.value,
                        payload_json=payload,
                        schema_version=model.schema_version,
                        created_at=model.created_at,
                        updated_at=model.updated_at,
                    )
                )
            else:
                record.model_name = model.model_name
                record.model_type = model.model_type.value
                record.framework = model.framework
                record.artifact_format = model.artifact_format
                record.lifecycle = model.lifecycle.value
                record.payload_json = payload
                record.schema_version = model.schema_version
                record.updated_at = model.updated_at
        return model

    def get_model(self, model_id: str) -> ModelArtifact:
        with self._database.session() as session:
            record = session.get(ModelArtifactRecord, model_id)
            if record is None:
                raise ModelArtifactError(
                    f"Model not found: {model_id}",
                    code="MODEL_NOT_FOUND",
                    context={"model_id": model_id},
                )
            return ModelArtifact.from_dict(json.loads(record.payload_json))

    def list_models(self, project_id: str | None = None) -> list[ModelArtifact]:
        statement = select(ModelArtifactRecord).order_by(
            ModelArtifactRecord.created_at, ModelArtifactRecord.model_id
        )
        with self._database.session() as session:
            models = [
                ModelArtifact.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]
        if project_id is not None:
            models = [
                m for m in models if m.resource_metadata.get("project_id") == project_id
            ]
        return models

    def delete_model(self, model_id: str) -> None:
        with self._database.session() as session:
            record = session.get(ModelArtifactRecord, model_id)
            if record is None:
                raise ModelArtifactError(
                    f"Model not found: {model_id}",
                    code="MODEL_NOT_FOUND",
                )
            for version in session.scalars(
                select(ModelVersionRecord).where(ModelVersionRecord.model_id == model_id)
            ).all():
                session.delete(version)
            session.delete(record)

    # -- versions ---------------------------------------------------------

    def save_version(self, version: ModelVersion) -> ModelVersion:
        with self._database.session() as session:
            existing = session.scalars(
                select(ModelVersionRecord).where(
                    ModelVersionRecord.model_id == version.model_id,
                    ModelVersionRecord.version == version.version,
                )
            ).first()
            if existing is not None:
                raise ModelArtifactError(
                    f"Version {version.version} already exists for model {version.model_id}",
                    code="MODEL_VERSION_DUPLICATE",
                    context={"model_id": version.model_id, "version": version.version},
                )
            session.add(
                ModelVersionRecord(
                    version_id=version.version_id,
                    model_id=version.model_id,
                    version=version.version,
                    artifact_format=version.artifact_format,
                    artifact_checksum=version.artifact_checksum,
                    payload_json=json.dumps(version.to_dict(), ensure_ascii=False),
                    created_at=version.created_at,
                )
            )
        return version

    def get_version(self, model_id: str, version: int) -> ModelVersion:
        with self._database.session() as session:
            record = session.scalars(
                select(ModelVersionRecord).where(
                    ModelVersionRecord.model_id == model_id,
                    ModelVersionRecord.version == version,
                )
            ).first()
            if record is None:
                raise ModelArtifactError(
                    f"Version {version} not found for model {model_id}",
                    code="MODEL_VERSION_NOT_FOUND",
                    context={"model_id": model_id, "version": version},
                )
            return ModelVersion.from_dict(json.loads(record.payload_json))

    def list_versions(self, model_id: str) -> list[ModelVersion]:
        statement = (
            select(ModelVersionRecord)
            .where(ModelVersionRecord.model_id == model_id)
            .order_by(ModelVersionRecord.version)
        )
        with self._database.session() as session:
            return [
                ModelVersion.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    # -- contracts --------------------------------------------------------

    def save_preprocessing_contract(
        self, contract: PreprocessingContract
    ) -> PreprocessingContract:
        with self._database.session() as session:
            record = session.get(PreprocessingContractRecord, contract.contract_id)
            payload = json.dumps(contract.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    PreprocessingContractRecord(
                        contract_id=contract.contract_id,
                        version=contract.version,
                        payload_json=payload,
                        created_at=contract.created_at,
                    )
                )
            else:
                record.version = contract.version
                record.payload_json = payload
        return contract

    def get_preprocessing_contract(self, contract_id: str) -> PreprocessingContract:
        with self._database.session() as session:
            record = session.get(PreprocessingContractRecord, contract_id)
            if record is None:
                raise ModelArtifactError(
                    f"Preprocessing contract not found: {contract_id}",
                    code="MODEL_CONTRACT_NOT_FOUND",
                )
            return PreprocessingContract.from_dict(json.loads(record.payload_json))

    def save_postprocessing_contract(
        self, contract: PostprocessingContract
    ) -> PostprocessingContract:
        with self._database.session() as session:
            record = session.get(PostprocessingContractRecord, contract.contract_id)
            payload = json.dumps(contract.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    PostprocessingContractRecord(
                        contract_id=contract.contract_id,
                        version=contract.version,
                        payload_json=payload,
                        created_at=contract.created_at,
                    )
                )
            else:
                record.version = contract.version
                record.payload_json = payload
        return contract

    def get_postprocessing_contract(self, contract_id: str) -> PostprocessingContract:
        with self._database.session() as session:
            record = session.get(PostprocessingContractRecord, contract_id)
            if record is None:
                raise ModelArtifactError(
                    f"Postprocessing contract not found: {contract_id}",
                    code="MODEL_CONTRACT_NOT_FOUND",
                )
            return PostprocessingContract.from_dict(json.loads(record.payload_json))

    def save_deployment_contract(self, contract: DeploymentContract) -> DeploymentContract:
        with self._database.session() as session:
            record = session.get(DeploymentContractRecord, contract.contract_id)
            payload = json.dumps(contract.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    DeploymentContractRecord(
                        contract_id=contract.contract_id,
                        model_id=contract.model_id,
                        model_version=contract.model_version,
                        target_id=contract.target_id,
                        runtime_id=contract.runtime_id,
                        compatibility_status=contract.compatibility_status.value,
                        payload_json=payload,
                        created_at=contract.created_at,
                    )
                )
            else:
                record.target_id = contract.target_id
                record.runtime_id = contract.runtime_id
                record.compatibility_status = contract.compatibility_status.value
                record.payload_json = payload
        return contract

    def get_deployment_contract(self, contract_id: str) -> DeploymentContract:
        with self._database.session() as session:
            record = session.get(DeploymentContractRecord, contract_id)
            if record is None:
                raise ModelArtifactError(
                    f"Deployment contract not found: {contract_id}",
                    code="MODEL_CONTRACT_NOT_FOUND",
                )
            return DeploymentContract.from_dict(json.loads(record.payload_json))

    def list_deployment_contracts(self, model_id: str) -> list[DeploymentContract]:
        statement = (
            select(DeploymentContractRecord)
            .where(DeploymentContractRecord.model_id == model_id)
            .order_by(DeploymentContractRecord.created_at)
        )
        with self._database.session() as session:
            return [
                DeploymentContract.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    # -- validation -------------------------------------------------------

    def save_validation_result(
        self, result: ModelValidationResult
    ) -> ModelValidationResult:
        with self._database.session() as session:
            record = session.get(ModelValidationRecord, result.validation_id)
            payload = json.dumps(result.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    ModelValidationRecord(
                        validation_id=result.validation_id,
                        model_id=result.model_id,
                        validation_type=result.validation_type.value,
                        status=result.status.value,
                        payload_json=payload,
                        created_at=result.created_at,
                    )
                )
            else:
                record.status = result.status.value
                record.payload_json = payload
        return result

    def list_validation_results(self, model_id: str) -> list[ModelValidationResult]:
        statement = (
            select(ModelValidationRecord)
            .where(ModelValidationRecord.model_id == model_id)
            .order_by(ModelValidationRecord.created_at)
        )
        with self._database.session() as session:
            return [
                ModelValidationResult.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]
