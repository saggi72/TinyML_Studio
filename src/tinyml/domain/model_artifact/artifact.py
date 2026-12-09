"""Model artifact and immutable version entities."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from tinyml.core.exceptions import ModelArtifactError
from tinyml.domain.model_artifact.contracts import (
    PostprocessingContract,
    PreprocessingContract,
)
from tinyml.domain.model_artifact.formats import ModelType
from tinyml.domain.model_artifact.lifecycle import ModelLifecycle
from tinyml.domain.model_artifact.operators import OperatorManifest
from tinyml.domain.model_artifact.quantization import QuantizationMetadata
from tinyml.domain.model_artifact.schemas import ModelInputSchema, ModelOutputSchema

MODEL_SCHEMA_VERSION = 1


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _require(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ModelArtifactError(
            f"Model field '{field_name}' must be a non-empty string",
            code="MODEL_INVALID",
            context={"field": field_name},
        )
    return value


@dataclass
class ModelVersion:
    """Immutable snapshot of one model version.

    Artifact bytes of a released version must never change; a change requires a new
    version. ``parent_version`` records lineage; different export formats of the same
    source model share the same ``model_id`` and ``version``.
    """

    version_id: str
    model_id: str
    version: int
    artifact_checksum: str
    artifact_format: str
    artifact_location: str
    artifact_size_bytes: int
    parent_version: int | None = None
    source_training_run: str | None = None
    source_experiment: str | None = None
    framework_version: str | None = None
    preprocessing_checksum: str | None = None
    metadata_checksum: str | None = None
    changelog: str = ""
    created_by: str = "user"
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        for name in ("version_id", "model_id", "artifact_checksum", "artifact_format",
                     "artifact_location"):
            _require(getattr(self, name), name)
        if self.version < 1:
            raise ModelArtifactError(
                "Model version must be >= 1",
                code="MODEL_INVALID",
                context={"field": "version"},
            )
        if self.parent_version is not None and self.parent_version >= self.version:
            raise ModelArtifactError(
                "Parent version must be lower than the version",
                code="MODEL_INVALID",
                context={"parent": self.parent_version, "version": self.version},
            )
        if self.artifact_size_bytes < 0:
            raise ModelArtifactError(
                "Artifact size must not be negative",
                code="MODEL_INVALID",
                context={"field": "artifact_size_bytes"},
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "version_id": self.version_id,
            "model_id": self.model_id,
            "version": self.version,
            "artifact_checksum": self.artifact_checksum,
            "artifact_format": self.artifact_format,
            "artifact_location": self.artifact_location,
            "artifact_size_bytes": self.artifact_size_bytes,
            "parent_version": self.parent_version,
            "source_training_run": self.source_training_run,
            "source_experiment": self.source_experiment,
            "framework_version": self.framework_version,
            "preprocessing_checksum": self.preprocessing_checksum,
            "metadata_checksum": self.metadata_checksum,
            "changelog": self.changelog,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelVersion:
        return cls(
            version_id=data["version_id"],
            model_id=data["model_id"],
            version=int(data["version"]),
            artifact_checksum=data["artifact_checksum"],
            artifact_format=data["artifact_format"],
            artifact_location=data["artifact_location"],
            artifact_size_bytes=int(data["artifact_size_bytes"]),
            parent_version=data.get("parent_version"),
            source_training_run=data.get("source_training_run"),
            source_experiment=data.get("source_experiment"),
            framework_version=data.get("framework_version"),
            preprocessing_checksum=data.get("preprocessing_checksum"),
            metadata_checksum=data.get("metadata_checksum"),
            changelog=data.get("changelog", ""),
            created_by=data.get("created_by", "user"),
            created_at=datetime.fromisoformat(data["created_at"]),
        )


@dataclass
class ModelArtifact:
    """Central model artifact entity."""

    model_id: str
    model_name: str
    model_type: ModelType
    framework: str
    artifact_format: str
    lifecycle: ModelLifecycle = ModelLifecycle.CREATED
    framework_version: str | None = None
    artifact_version: str = "1"
    source_experiment_id: str | None = None
    source_training_run_id: str | None = None
    artifact_location: str | None = None
    artifact_size_bytes: int | None = None
    checksum: str | None = None
    checksum_algorithm: str = "sha256"
    input_schema: tuple[ModelInputSchema, ...] = ()
    output_schema: tuple[ModelOutputSchema, ...] = ()
    preprocessing_contract_id: str | None = None
    postprocessing_contract_id: str | None = None
    operator_manifest: OperatorManifest = field(default_factory=OperatorManifest)
    quantization_metadata: QuantizationMetadata = field(
        default_factory=QuantizationMetadata
    )
    resource_metadata: dict[str, Any] = field(default_factory=dict)
    validation_status: str = "NOT_VERIFIED"
    deployment_status: str = "NOT_READY"
    schema_version: int = MODEL_SCHEMA_VERSION
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        _require(self.model_id, "model_id")
        _require(self.model_name, "model_name")
        _require(self.framework, "framework")
        _require(self.artifact_format, "artifact_format")

    @classmethod
    def create(
        cls,
        model_name: str,
        model_type: ModelType,
        framework: str,
        artifact_format: str,
        *,
        framework_version: str | None = None,
    ) -> ModelArtifact:
        return cls(
            model_id=uuid.uuid4().hex,
            model_name=model_name,
            model_type=model_type,
            framework=framework,
            artifact_format=artifact_format,
            framework_version=framework_version,
        )

    def transition(self, target: ModelLifecycle) -> None:
        from tinyml.domain.model_artifact.lifecycle import validate_lifecycle_transition

        validate_lifecycle_transition(self.lifecycle, target)
        self.lifecycle = target
        self.updated_at = _utc_now()

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "model_name": self.model_name,
            "model_type": self.model_type.value,
            "framework": self.framework,
            "framework_version": self.framework_version,
            "artifact_format": self.artifact_format,
            "artifact_version": self.artifact_version,
            "lifecycle": self.lifecycle.value,
            "source_experiment_id": self.source_experiment_id,
            "source_training_run_id": self.source_training_run_id,
            "artifact_location": self.artifact_location,
            "artifact_size_bytes": self.artifact_size_bytes,
            "checksum": self.checksum,
            "checksum_algorithm": self.checksum_algorithm,
            "input_schema": [s.to_dict() for s in self.input_schema],
            "output_schema": [s.to_dict() for s in self.output_schema],
            "preprocessing_contract_id": self.preprocessing_contract_id,
            "postprocessing_contract_id": self.postprocessing_contract_id,
            "operator_manifest": self.operator_manifest.to_list(),
            "quantization_metadata": self.quantization_metadata.to_dict(),
            "resource_metadata": self.resource_metadata,
            "validation_status": self.validation_status,
            "deployment_status": self.deployment_status,
            "schema_version": self.schema_version,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelArtifact:
        return cls(
            model_id=data["model_id"],
            model_name=data["model_name"],
            model_type=ModelType(data["model_type"]),
            framework=data["framework"],
            framework_version=data.get("framework_version"),
            artifact_format=data["artifact_format"],
            artifact_version=data.get("artifact_version", "1"),
            lifecycle=ModelLifecycle(data.get("lifecycle", ModelLifecycle.CREATED.value)),
            source_experiment_id=data.get("source_experiment_id"),
            source_training_run_id=data.get("source_training_run_id"),
            artifact_location=data.get("artifact_location"),
            artifact_size_bytes=data.get("artifact_size_bytes"),
            checksum=data.get("checksum"),
            checksum_algorithm=data.get("checksum_algorithm", "sha256"),
            input_schema=tuple(
                ModelInputSchema.from_dict(s) for s in data.get("input_schema", [])
            ),
            output_schema=tuple(
                ModelOutputSchema.from_dict(s) for s in data.get("output_schema", [])
            ),
            preprocessing_contract_id=data.get("preprocessing_contract_id"),
            postprocessing_contract_id=data.get("postprocessing_contract_id"),
            operator_manifest=OperatorManifest.from_list(data.get("operator_manifest")),
            quantization_metadata=QuantizationMetadata.from_dict(
                data.get("quantization_metadata")
            ),
            resource_metadata=data.get("resource_metadata", {}),
            validation_status=data.get("validation_status", "NOT_VERIFIED"),
            deployment_status=data.get("deployment_status", "NOT_READY"),
            schema_version=int(data.get("schema_version", MODEL_SCHEMA_VERSION)),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
        )


@dataclass
class PreprocessingContractRecord:
    """Wrapper so contracts can be stored and referenced by id."""

    contract: PreprocessingContract


@dataclass
class PostprocessingContractRecord:
    """Wrapper so contracts can be stored and referenced by id."""

    contract: PostprocessingContract
