"""Thread-safe event bus with subscriber error isolation.

Design notes:

- Subscribers are registered per event type. The wildcard ``"*"`` receives every event.
- Publishing is synchronous on the caller's thread. A failing subscriber is logged and
  removed from the delivery loop for that event; it never stops other subscribers.
- The bus keeps a bounded history of recent events for diagnostics and GUI replay.
- GUI code must not subscribe directly from worker threads; the GUI event bridge
  re-emits events through Qt signals so delivery happens on the GUI thread.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from tinyml.core.events.event import Event

Subscriber = Callable[[Event], None]

logger = logging.getLogger(__name__)

WILDCARD = "*"


@dataclass(frozen=True)
class Subscription:
    """Handle returned by :meth:`EventBus.subscribe`."""

    event_type: str
    subscriber: Subscriber = field(compare=False, repr=False)


class EventBus:
    """Synchronous, thread-safe publish/subscribe bus."""

    def __init__(self, history_size: int = 200) -> None:
        self._lock = threading.RLock()
        self._subscribers: dict[str, list[Subscriber]] = {}
        self._history: deque[Event] = deque(maxlen=history_size)

    # -- subscription -----------------------------------------------------

    def subscribe(self, event_type: str, subscriber: Subscriber) -> Subscription:
        """Register ``subscriber`` for ``event_type`` (or ``"*"`` for all events)."""
        with self._lock:
            self._subscribers.setdefault(event_type, []).append(subscriber)
        return Subscription(event_type=event_type, subscriber=subscriber)

    def unsubscribe(self, subscription: Subscription) -> None:
        """Remove a previously registered subscription. Unknown handles are ignored."""
        with self._lock:
            subscribers = self._subscribers.get(subscription.event_type, [])
            if subscription.subscriber in subscribers:
                subscribers.remove(subscription.subscriber)
            if not subscribers:
                self._subscribers.pop(subscription.event_type, None)

    def subscriber_count(self, event_type: str) -> int:
        with self._lock:
            return len(self._subscribers.get(event_type, []))

    # -- publishing -------------------------------------------------------

    def publish(self, event: Event) -> None:
        """Deliver ``event`` to all matching subscribers with error isolation."""
        with self._lock:
            targets = list(self._subscribers.get(event.event_type, []))
            targets.extend(self._subscribers.get(WILDCARD, []))
            self._history.append(event)

        for subscriber in targets:
            try:
                subscriber(event)
            except Exception:  # noqa: BLE001 - isolation boundary, must not propagate
                logger.exception(
                    "Event subscriber failed",
                    extra={
                        "event_type": event.event_type,
                        "subscriber": getattr(subscriber, "__qualname__", repr(subscriber)),
                    },
                )

    def emit(self, event_type: str, payload: dict | None = None, **kwargs) -> Event:
        """Convenience helper: build an :class:`Event` and publish it."""
        event = Event(event_type=event_type, payload=payload or {}, **kwargs)
        self.publish(event)
        return event

    # -- diagnostics ------------------------------------------------------

    @property
    def history(self) -> list[Event]:
        """Snapshot of the most recent events (oldest first)."""
        with self._lock:
            return list(self._history)
