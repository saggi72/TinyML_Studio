"""Deployment use cases: compatibility checks and adapter dispatch."""

from __future__ import annotations

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.domain.deployment.contracts import DeploymentRequest, DeploymentResult
from tinyml.domain.deployment.registry import DeploymentAdapterRegistry
from tinyml.domain.deployment.results import CompatibilityStatus


class DeploymentService:
    """Coordinates deployment requests against registered adapters.

    Phase 01 has no concrete adapters, so every request honestly resolves to
    ``NOT_IMPLEMENTED``.
    """

    def __init__(self, registry: DeploymentAdapterRegistry, event_bus: EventBus) -> None:
        self._registry = registry
        self._event_bus = event_bus

    def check_compatibility(self, request: DeploymentRequest) -> CompatibilityStatus:
        return self._registry.check_compatibility(request)

    def request_deployment(self, request: DeploymentRequest) -> DeploymentResult:
        """Dispatch a deployment request to the first supporting adapter."""
        self._event_bus.emit(
            EventType.DEPLOYMENT_REQUESTED,
            {"model_id": request.model_id, "target_id": request.target_id},
            source="deployment_service",
        )
        for adapter in self._registry.list_adapters():
            if adapter.supports(request):
                result = adapter.execute(request)
                event = EventType.DEPLOYMENT_COMPLETED if result.ok else EventType.DEPLOYMENT_FAILED
                self._event_bus.emit(
                    event,
                    {"model_id": request.model_id, "status": result.status},
                    source="deployment_service",
                )
                return result
        return DeploymentResult(
            ok=False,
            status=CompatibilityStatus.NOT_IMPLEMENTED.value,
            message=(
                "No deployment adapter is registered for this request "
                "(Phase 01 foundation only)"
            ),
        )
