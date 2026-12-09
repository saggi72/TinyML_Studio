"""Runtime service: public application API for the runtime adapter framework (ADP-M03)."""

from __future__ import annotations

import logging
from typing import Any

from tinyml.application.runtime.compatibility_evaluator import CompatibilityEvaluator
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import RuntimeErrorBase
from tinyml.domain.model_artifact.repository import ModelArtifactRepository
from tinyml.domain.runtime.adapter import (
    DetectionContext,
    ModelArtifactVersionRef,
    RuntimeInstallationRecord,
)
from tinyml.domain.runtime.compatibility import CompatibilityReport, CompatibilityRequest
from tinyml.domain.runtime.descriptor import RuntimeDescriptor
from tinyml.domain.runtime.registry import RuntimeAdapterRegistry
from tinyml.domain.runtime.status import RuntimeInstallationStatus

logger = logging.getLogger("tinyml.runtime.service")


class RuntimeService:
    """Lists runtimes, detects installations and evaluates compatibility."""

    def __init__(
        self,
        registry: RuntimeAdapterRegistry,
        evaluator: CompatibilityEvaluator,
        model_repository: ModelArtifactRepository,
        hardware_repository: Any,
        runtime_repository: Any,
        event_bus: EventBus,
    ) -> None:
        self._registry = registry
        self._evaluator = evaluator
        self._model_repository = model_repository
        self._hardware_repository = hardware_repository
        self._runtime_repository = runtime_repository
        self._event_bus = event_bus

    # -- descriptors ------------------------------------------------------

    def list_runtimes(self) -> list[RuntimeDescriptor]:
        return self._registry.list_descriptors()

    def get_descriptor(self, runtime_id: str) -> RuntimeDescriptor:
        return self._registry.get(runtime_id).descriptor()

    def register_runtime(self, adapter: Any) -> None:
        self._registry.register(adapter)
        descriptor = adapter.descriptor()
        self._runtime_repository.save_descriptor(descriptor)
        self._event_bus.emit(
            EventType.RUNTIME_REGISTERED,
            {"runtime_id": descriptor.runtime_id, "display_name": descriptor.display_name},
            source="runtime_service",
        )

    # -- detection --------------------------------------------------------

    def detect(
        self, runtime_id: str | None = None, ctx: DetectionContext | None = None
    ) -> list[RuntimeInstallationRecord]:
        """Detect one runtime or all registered runtimes."""
        ctx = ctx or DetectionContext()
        adapters = (
            [self._registry.get(runtime_id)]
            if runtime_id is not None
            else self._registry.list_adapters()
        )
        records: list[RuntimeInstallationRecord] = []
        for adapter in adapters:
            record = adapter.detect_installation(ctx)
            self._runtime_repository.save_installation(record)
            records.append(record)
            self._event_bus.emit(
                EventType.RUNTIME_DETECTION_COMPLETED,
                {
                    "runtime_id": record.runtime_id,
                    "status": record.status.value,
                    "detected_version": record.detected_version,
                },
                source="runtime_service",
            )
        return records

    def list_installations(self, runtime_id: str | None = None) -> list[RuntimeInstallationRecord]:
        return self._runtime_repository.list_installations(runtime_id)

    # -- compatibility ----------------------------------------------------

    def evaluate_compatibility(
        self,
        artifact_version_id: str,
        target_profile_id: str,
        runtime_id: str,
        *,
        model_id: str | None = None,
        model_version: int | None = None,
        deployment_contract_id: str | None = None,
        runtime_config: dict[str, Any] | None = None,
    ) -> CompatibilityReport:
        """Evaluate one runtime against one artifact version and target profile."""
        try:
            adapter = self._registry.get(runtime_id)
            descriptor = adapter.descriptor()

            model, version = self._resolve_model(artifact_version_id, model_id, model_version)
            target = self._hardware_repository.get_target(target_profile_id)
            contract = self._resolve_contract(deployment_contract_id)

            installation = self._latest_installation_status(runtime_id)
            request = CompatibilityRequest(
                artifact=ModelArtifactVersionRef(
                    model_id=model.model_id,
                    version=version.version,
                    version_id=version.version_id,
                    artifact_format=version.artifact_format,
                    artifact_checksum=version.artifact_checksum,
                ),
                target_profile_id=target_profile_id,
                runtime_id=runtime_id,
                deployment_contract_id=deployment_contract_id,
                runtime_config=runtime_config or {},
            )
            report = self._evaluator.evaluate(
                request, descriptor, model, target, contract, installation
            )
            self._runtime_repository.save_report(report)
            self._event_bus.emit(
                EventType.COMPATIBILITY_EVALUATED,
                {
                    "report_id": report.report_id,
                    "runtime_id": runtime_id,
                    "target_profile_id": target_profile_id,
                    "overall_status": report.overall_status.value,
                    "content_hash": report.content_hash(),
                },
                source="runtime_service",
            )
            return report
        except RuntimeErrorBase as exc:
            self._event_bus.emit(
                EventType.COMPATIBILITY_EVALUATION_FAILED,
                {"runtime_id": runtime_id, "error": str(exc), "code": exc.code},
                source="runtime_service",
            )
            raise

    def get_report(self, report_id: str) -> CompatibilityReport:
        return self._runtime_repository.get_report(report_id)

    def list_reports(
        self,
        artifact_version_id: str | None = None,
        target_profile_id: str | None = None,
    ) -> list[CompatibilityReport]:
        return self._runtime_repository.list_reports(artifact_version_id, target_profile_id)

    # -- internals --------------------------------------------------------

    def _resolve_model(
        self, artifact_version_id: str, model_id: str | None, model_version: int | None
    ) -> tuple[Any, Any]:
        if model_id is not None and model_version is not None:
            model = self._model_repository.get_model(model_id)
            version = self._model_repository.get_version(model_id, model_version)
            return model, version
        # Search all models for the version id.
        for model in self._model_repository.list_models():
            for version in self._model_repository.list_versions(model.model_id):
                if version.version_id == artifact_version_id:
                    return model, version
        raise RuntimeErrorBase(
            f"Artifact version not found: {artifact_version_id}",
            code="RUNTIME_ARTIFACT_NOT_FOUND",
            context={"artifact_version_id": artifact_version_id},
        )

    def _resolve_contract(self, contract_id: str | None) -> Any:
        if contract_id is None:
            return None
        return self._model_repository.get_deployment_contract(contract_id)

    def _latest_installation_status(self, runtime_id: str) -> RuntimeInstallationStatus:
        records = self._runtime_repository.list_installations(runtime_id)
        if not records:
            return RuntimeInstallationStatus.UNKNOWN
        return records[-1].status
