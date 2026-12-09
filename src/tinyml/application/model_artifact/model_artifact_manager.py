"""Model artifact manager: import, versions, integrity (ADP-M02)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import ModelArtifactError
from tinyml.domain.model_artifact.artifact import ModelArtifact, ModelVersion
from tinyml.domain.model_artifact.formats import ModelType, get_builtin_format
from tinyml.domain.model_artifact.lifecycle import ModelLifecycle
from tinyml.domain.model_artifact.repository import ModelArtifactRepository
from tinyml.infrastructure.model_artifact.storage import ModelArtifactStorage
from tinyml.infrastructure.storage.dataset_storage import compute_checksum


class ModelArtifactManager:
    """Coordinates model import, versioning and integrity checks."""

    def __init__(
        self,
        repository: ModelArtifactRepository,
        event_bus: EventBus,
    ) -> None:
        self._repository = repository
        self._event_bus = event_bus

    # -- create / import --------------------------------------------------

    def create_model(
        self,
        model_name: str,
        model_type: ModelType,
        framework: str,
        artifact_format: str,
        *,
        framework_version: str | None = None,
        project_id: str | None = None,
    ) -> ModelArtifact:
        model = ModelArtifact.create(
            model_name=model_name,
            model_type=model_type,
            framework=framework,
            artifact_format=artifact_format,
            framework_version=framework_version,
        )
        if project_id is not None:
            model.resource_metadata["project_id"] = project_id
        self._repository.save_model(model)
        self._event_bus.emit(
            EventType.MODEL_ARTIFACT_CREATED,
            {"model_id": model.model_id, "model_name": model.model_name},
            source="model_artifact_manager",
        )
        return model

    def import_model(
        self,
        source_path: Path,
        model_format: str,
        project_path: Path,
        *,
        model_name: str | None = None,
        model_type: ModelType = ModelType.CUSTOM,
        framework: str = "unknown",
        project_id: str | None = None,
    ) -> tuple[ModelArtifact, ModelVersion]:
        """Import a model file into versioned storage and persist metadata."""
        if not source_path.is_file():
            raise ModelArtifactError(
                f"Source model file not found: {source_path}",
                code="MODEL_IMPORT_SOURCE_MISSING",
            )
        declared = get_builtin_format(model_format)
        if declared is None:
            raise ModelArtifactError(
                f"Unknown model format: {model_format}",
                code="MODEL_FORMAT_UNKNOWN",
                context={"format_id": model_format},
            )

        model = self.create_model(
            model_name=model_name or source_path.stem,
            model_type=model_type,
            framework=framework,
            artifact_format=model_format,
            project_id=project_id,
        )
        storage = ModelArtifactStorage(project_path)
        storage.create_model_dir(model.model_id)
        storage.create_version_dir(model.model_id, 1)
        stored = storage.store_model_file(model.model_id, 1, source_path)

        version = ModelVersion(
            version_id=f"{model.model_id}-v1",
            model_id=model.model_id,
            version=1,
            artifact_checksum=stored.checksum,
            artifact_format=model_format,
            artifact_location=stored.relative_path,
            artifact_size_bytes=stored.size_bytes,
        )
        self._repository.save_version(version)

        model.artifact_location = stored.relative_path
        model.artifact_size_bytes = stored.size_bytes
        model.checksum = stored.checksum
        self._repository.save_model(model)

        storage.write_json(
            model.model_id,
            1,
            "manifest.json",
            {
                "model_id": model.model_id,
                "model_name": model.model_name,
                "model_type": model.model_type.value,
                "framework": model.framework,
                "artifact_format": model.artifact_format,
                "checksum": stored.checksum,
                "size_bytes": stored.size_bytes,
            },
        )
        self._event_bus.emit(
            EventType.MODEL_ARTIFACT_IMPORTED,
            {
                "model_id": model.model_id,
                "version": 1,
                "format": model_format,
                "checksum": stored.checksum,
            },
            source="model_artifact_manager",
        )
        return model, version

    # -- read -------------------------------------------------------------

    def get_model(self, model_id: str) -> ModelArtifact:
        return self._repository.get_model(model_id)

    def list_models(self, project_id: str | None = None) -> list[ModelArtifact]:
        return self._repository.list_models(project_id)

    def get_version(self, model_id: str, version: int) -> ModelVersion:
        return self._repository.get_version(model_id, version)

    def list_versions(self, model_id: str) -> list[ModelVersion]:
        return self._repository.list_versions(model_id)

    # -- versions ---------------------------------------------------------

    def create_version(
        self,
        model_id: str,
        source_path: Path,
        project_path: Path,
        *,
        changelog: str = "",
        artifact_format: str | None = None,
    ) -> ModelVersion:
        """Create the next immutable version of an existing model."""
        model = self._repository.get_model(model_id)
        versions = self._repository.list_versions(model_id)
        next_number = (versions[-1].version + 1) if versions else 1
        parent = versions[-1].version if versions else None

        storage = ModelArtifactStorage(project_path)
        storage.create_version_dir(model_id, next_number)
        stored = storage.store_model_file(model_id, next_number, source_path)

        version = ModelVersion(
            version_id=f"{model_id}-v{next_number}",
            model_id=model_id,
            version=next_number,
            artifact_checksum=stored.checksum,
            artifact_format=artifact_format or model.artifact_format,
            artifact_location=stored.relative_path,
            artifact_size_bytes=stored.size_bytes,
            parent_version=parent,
            changelog=changelog,
        )
        self._repository.save_version(version)
        self._event_bus.emit(
            EventType.MODEL_VERSION_CREATED,
            {"model_id": model_id, "version": next_number, "parent": parent},
            source="model_artifact_manager",
        )
        return version

    # -- lifecycle --------------------------------------------------------

    def archive_model(self, model_id: str, project_path: Path) -> ModelArtifact:
        model = self._repository.get_model(model_id)
        model.transition(ModelLifecycle.ARCHIVED)
        self._repository.save_model(model)
        ModelArtifactStorage(project_path).archive_model(model_id)
        return model

    # -- integrity --------------------------------------------------------

    def validate_artifact_integrity(
        self, model_id: str, version: int, project_path: Path
    ) -> bool:
        """Return ``True`` when the stored file matches the recorded checksum."""
        record = self._repository.get_version(model_id, version)
        storage = ModelArtifactStorage(project_path)
        return storage.verify_model_file(model_id, version, record.artifact_checksum)

    # -- lineage ----------------------------------------------------------

    def get_lineage(self, model_id: str) -> list[dict[str, Any]]:
        """Return version lineage in ascending order."""
        versions = self._repository.list_versions(model_id)
        return [
            {
                "version": v.version,
                "parent_version": v.parent_version,
                "artifact_format": v.artifact_format,
                "checksum": v.artifact_checksum,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ]

    # -- export -----------------------------------------------------------

    def export_manifest(self, model_id: str, version: int, path: Path) -> None:
        """Write a model manifest JSON for external tooling."""
        model = self._repository.get_model(model_id)
        record = self._repository.get_version(model_id, version)
        data = {
            "model": model.to_dict(),
            "version": record.to_dict(),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def checksum_file(path: Path) -> str:
    """Convenience wrapper around the shared checksum utility."""
    return compute_checksum(path)
