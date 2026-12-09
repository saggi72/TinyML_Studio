"""Event bridge: delivers event-bus events to the GUI thread.

The event bus publishes synchronously on the publishing thread. Worker threads must not
touch widgets, so this bridge re-emits every event through a Qt signal; Qt delivers the
signal to the GUI thread with a queued connection.
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal

from tinyml.core.events.event import Event
from tinyml.core.events.event_bus import EventBus, Subscription


class EventBridge(QObject):
    """Forwards event-bus events to GUI subscribers on the GUI thread."""

    event_received = pyqtSignal(object)

    def __init__(self, event_bus: EventBus, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._event_bus = event_bus
        self._subscription: Subscription = event_bus.subscribe("*", self._on_event)

    def _on_event(self, event: Event) -> None:
        # Emitting a signal is thread-safe; delivery to slots is queued when the
        # receiver lives on another thread.
        self.event_received.emit(event)

    def close(self) -> None:
        self._event_bus.unsubscribe(self._subscription)
