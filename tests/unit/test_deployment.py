"""Unit tests for deployment contracts and registry."""

from __future__ import annotations

import pytest

from tinyml.application.deployment.deployment_service import DeploymentService
from tinyml.core.events.event_bus import EventBus
from tinyml.core.exceptions import DeploymentError
from tinyml.domain.deployment.contracts import (
    AdapterCapability,
    DeploymentAdapter,
    DeploymentMode,
    DeploymentRequest,
    DeploymentResult,
    SourceLanguage,
)
from tinyml.domain.deployment.registry import DeploymentAdapterRegistry
from tinyml.domain.deployment.results import CompatibilityStatus


class _FakeAdapter(DeploymentAdapter):
    adapter_id = "fake"

    def capabilities(self) -> list[AdapterCapability]:
        return [AdapterCapability(name="export", supported=True)]

    def supports(self, request: DeploymentRequest) -> bool:
        return request.mode == DeploymentMode.MODEL_EXPORT

    def execute(self, request: DeploymentRequest) -> DeploymentResult:
        return DeploymentResult(ok=True, status="PASSED", message="fake")


def _request(mode: DeploymentMode = DeploymentMode.MODEL_EXPORT) -> DeploymentRequest:
    return DeploymentRequest(model_id="m1", target_id="t1", mode=mode)


def test_empty_registry_reports_not_implemented() -> None:
    registry = DeploymentAdapterRegistry()
    assert registry.check_compatibility(_request()) == CompatibilityStatus.NOT_IMPLEMENTED


def test_registry_supported_request() -> None:
    registry = DeploymentAdapterRegistry()
    registry.register(_FakeAdapter())

    assert registry.check_compatibility(_request()) == CompatibilityStatus.SUPPORTED


def test_registry_unsupported_request() -> None:
    registry = DeploymentAdapterRegistry()
    registry.register(_FakeAdapter())

    status = registry.check_compatibility(_request(DeploymentMode.NATIVE_SOURCE))

    assert status == CompatibilityStatus.NOT_SUPPORTED


def test_duplicate_adapter_rejected() -> None:
    registry = DeploymentAdapterRegistry()
    registry.register(_FakeAdapter())

    with pytest.raises(DeploymentError, match="Duplicate"):
        registry.register(_FakeAdapter())


def test_adapter_without_id_rejected() -> None:
    class _NoId(DeploymentAdapter):
        adapter_id = ""

        def capabilities(self):  # noqa: ANN201
            return []

        def supports(self, request):  # noqa: ANN001, ANN201
            return False

        def execute(self, request):  # noqa: ANN001, ANN201
            return DeploymentResult(ok=False, status="NOT_IMPLEMENTED")

    with pytest.raises(DeploymentError, match="adapter_id"):
        DeploymentAdapterRegistry().register(_NoId())


def test_unknown_adapter_raises() -> None:
    with pytest.raises(DeploymentError, match="Unknown"):
        DeploymentAdapterRegistry().get("missing")


def test_service_without_adapters_returns_not_implemented() -> None:
    service = DeploymentService(DeploymentAdapterRegistry(), EventBus())

    result = service.request_deployment(_request())

    assert result.ok is False
    assert result.status == CompatibilityStatus.NOT_IMPLEMENTED.value


def test_service_dispatches_to_supporting_adapter() -> None:
    registry = DeploymentAdapterRegistry()
    registry.register(_FakeAdapter())
    service = DeploymentService(registry, EventBus())

    result = service.request_deployment(_request())

    assert result.ok is True
    assert result.status == "PASSED"


def test_source_language_enum() -> None:
    assert SourceLanguage.C.value == "c"
    assert SourceLanguage.CPP.value == "cpp"
