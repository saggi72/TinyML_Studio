"""Application context: owns the service registry and shared infrastructure objects."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from tinyml.core.events.event_bus import EventBus
from tinyml.core.service_registry import ServiceRegistry


@dataclass
class ApplicationContext:
    """Single composition object passed to application services and the GUI.

    The context is created once by the bootstrap sequence. It exposes the event bus and
    the service registry; concrete services (project manager, task manager, repositories)
    are registered in the registry during bootstrap.
    """

    event_bus: EventBus = field(default_factory=EventBus)
    services: ServiceRegistry = field(default_factory=ServiceRegistry)
    config: Any = None
    paths: Any = None
    _shutdown_callbacks: list[Any] = field(default_factory=list, repr=False)

    def register_shutdown_callback(self, callback) -> None:  # noqa: ANN001
        """Register a callable executed during graceful shutdown (LIFO order)."""
        self._shutdown_callbacks.append(callback)

    def shutdown(self) -> None:
        """Run shutdown callbacks in reverse registration order."""
        while self._shutdown_callbacks:
            callback = self._shutdown_callbacks.pop()
            callback()
