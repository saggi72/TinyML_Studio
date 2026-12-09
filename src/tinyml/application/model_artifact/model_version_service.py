"""Model version service: comparison, lineage and immutability checks (ADP-M02)."""

from __future__ import annotations

from typing import Any

from tinyml.core.exceptions import ModelArtifactError
from tinyml.domain.model_artifact.artifact import ModelVersion
from tinyml.domain.model_artifact.repository import ModelArtifactRepository


class ModelVersionService:
    """Version comparison, lineage and immutability validation."""

    def __init__(self, repository: ModelArtifactRepository) -> None:
        self._repository = repository

    def create_version(self, version: ModelVersion) -> ModelVersion:
        return self._repository.save_version(version)

    def compare_versions(self, model_id: str, left: int, right: int) -> dict[str, Any]:
        left_version = self._repository.get_version(model_id, left)
        right_version = self._repository.get_version(model_id, right)
        return {
            "same_checksum": left_version.artifact_checksum == right_version.artifact_checksum,
            "same_format": left_version.artifact_format == right_version.artifact_format,
            "left_size": left_version.artifact_size_bytes,
            "right_size": right_version.artifact_size_bytes,
            "left_created_at": left_version.created_at.isoformat(),
            "right_created_at": right_version.created_at.isoformat(),
        }

    def get_lineage(self, model_id: str) -> list[dict[str, Any]]:
        versions = self._repository.list_versions(model_id)
        return [
            {
                "version": v.version,
                "parent_version": v.parent_version,
                "artifact_format": v.artifact_format,
                "checksum": v.artifact_checksum,
            }
            for v in versions
        ]

    def validate_immutability(self, model_id: str, version: int, expected_checksum: str) -> bool:
        """Return ``True`` when the recorded checksum matches ``expected_checksum``.

        A released version's artifact bytes must never change; a mismatch means the
        artifact was modified outside the versioning workflow.
        """
        record = self._repository.get_version(model_id, version)
        if record.artifact_checksum != expected_checksum:
            raise ModelArtifactError(
                f"Artifact checksum changed for {model_id} v{version}",
                code="MODEL_VERSION_IMMUTABILITY_VIOLATION",
                context={
                    "model_id": model_id,
                    "version": version,
                    "recorded": record.artifact_checksum,
                    "actual": expected_checksum,
                },
            )
        return True
