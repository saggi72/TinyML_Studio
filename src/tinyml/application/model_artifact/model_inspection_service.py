"""Model inspection service (ADP-M02)."""

from __future__ import annotations

from pathlib import Path

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import ModelInspectionError
from tinyml.domain.model_artifact.inspector import (
    InspectionResult,
    ModelInspectorRegistry,
)
from tinyml.domain.model_artifact.lifecycle import ModelLifecycle
from tinyml.domain.model_artifact.repository import ModelArtifactRepository
from tinyml.infrastructure.model_artifact.storage import ModelArtifactStorage


class ModelInspectionService:
    """Runs model inspectors and records the result on the model artifact."""

    def __init__(
        self,
        repository: ModelArtifactRepository,
        registry: ModelInspectorRegistry,
        event_bus: EventBus,
    ) -> None:
        self._repository = repository
        self._registry = registry
        self._event_bus = event_bus
        self._results: dict[str, InspectionResult] = {}

    def inspect_model(
        self, model_id: str, version: int, project_path: Path
    ) -> InspectionResult:
        """Inspect a stored model version with the matching inspector."""
        model = self._repository.get_model(model_id)
        record = self._repository.get_version(model_id, version)
        storage = ModelArtifactStorage(project_path)
        path = storage.model_file_path(model_id, version)

        inspector = self._registry.resolve(record.artifact_format)
        result = inspector.inspect(model_id, path)

        model.input_schema = result.input_schema
        model.output_schema = result.output_schema
        model.operator_manifest = result.operators
        model.quantization_metadata = result.quantization
        if model.lifecycle == ModelLifecycle.CREATED:
            model.transition(ModelLifecycle.INSPECTED)
        self._repository.save_model(model)

        self._results[f"{model_id}:{version}"] = result
        self._event_bus.emit(
            EventType.MODEL_ARTIFACT_INSPECTED,
            {
                "model_id": model_id,
                "version": version,
                "inspector_id": result.inspector_id,
                "input_count": len(result.input_schema),
                "output_count": len(result.output_schema),
            },
            source="model_inspection_service",
        )
        return result

    def get_inspection_result(self, model_id: str, version: int) -> InspectionResult | None:
        return self._results.get(f"{model_id}:{version}")

    def validate_model_structure(self, model_id: str, version: int, project_path: Path) -> bool:
        """Return ``True`` when the inspector can parse the artifact."""
        record = self._repository.get_version(model_id, version)
        storage = ModelArtifactStorage(project_path)
        path = storage.model_file_path(model_id, version)
        try:
            inspector = self._registry.resolve(record.artifact_format)
        except ModelInspectionError:
            return False
        return inspector.validate_artifact(path)
