"""Simple service registry used by the application context.

This is deliberately not a DI framework: services are registered by type (or by an
explicit key) during bootstrap and resolved by consumers.
"""

from __future__ import annotations

from typing import Any, TypeVar

from tinyml.core.exceptions import ApplicationError

T = TypeVar("T")


class ServiceRegistry:
    """Type-keyed service container."""

    def __init__(self) -> None:
        self._services: dict[Any, Any] = {}

    def register(self, key: Any, service: Any) -> None:
        """Register ``service`` under ``key``. Duplicate keys are rejected."""
        if key in self._services:
            raise ApplicationError(
                f"Service already registered: {key!r}",
                code="SERVICE_DUPLICATE",
            )
        self._services[key] = service

    def register_instance(self, service: Any) -> None:
        """Register a service under its concrete type."""
        self.register(type(service), service)

    def resolve(self, key: Any) -> Any:
        """Return the service registered under ``key``."""
        try:
            return self._services[key]
        except KeyError as exc:
            raise ApplicationError(
                f"Service not registered: {key!r}",
                code="SERVICE_NOT_FOUND",
            ) from exc

    def try_resolve(self, key: Any) -> Any | None:
        return self._services.get(key)

    def contains(self, key: Any) -> bool:
        return key in self._services

    def keys(self) -> list[Any]:
        return list(self._services.keys())
