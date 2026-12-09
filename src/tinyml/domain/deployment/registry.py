"""Deployment adapter registry."""

from __future__ import annotations

from tinyml.core.exceptions import DeploymentError
from tinyml.domain.deployment.contracts import (
    AdapterCapability,
    DeploymentAdapter,
    DeploymentRequest,
)
from tinyml.domain.deployment.results import CompatibilityStatus


class DeploymentAdapterRegistry:
    """Registry of deployment adapters with capability queries."""

    def __init__(self) -> None:
        self._adapters: dict[str, DeploymentAdapter] = {}

    def register(self, adapter: DeploymentAdapter) -> None:
        if not adapter.adapter_id:
            raise DeploymentError(
                "Adapter must declare a non-empty adapter_id",
                code="INVALID_ADAPTER",
            )
        if adapter.adapter_id in self._adapters:
            raise DeploymentError(
                f"Duplicate deployment adapter id: {adapter.adapter_id}",
                code="DUPLICATE_ADAPTER",
            )
        self._adapters[adapter.adapter_id] = adapter

    def get(self, adapter_id: str) -> DeploymentAdapter:
        try:
            return self._adapters[adapter_id]
        except KeyError as exc:
            raise DeploymentError(
                f"Unknown deployment adapter: {adapter_id}",
                code="ADAPTER_NOT_FOUND",
            ) from exc

    def list_adapters(self) -> list[DeploymentAdapter]:
        return sorted(self._adapters.values(), key=lambda a: a.adapter_id)

    def capabilities(self, adapter_id: str) -> list[AdapterCapability]:
        return self.get(adapter_id).capabilities()

    def check_compatibility(self, request: DeploymentRequest) -> CompatibilityStatus:
        """Return the best compatibility status across registered adapters.

        With no adapters registered the honest answer is ``NOT_IMPLEMENTED``.
        """
        if not self._adapters:
            return CompatibilityStatus.NOT_IMPLEMENTED
        if any(adapter.supports(request) for adapter in self._adapters.values()):
            return CompatibilityStatus.SUPPORTED
        return CompatibilityStatus.NOT_SUPPORTED

    def __len__(self) -> int:
        return len(self._adapters)
