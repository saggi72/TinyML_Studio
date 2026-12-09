"""Event value object."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Event:
    """Immutable event published on the event bus.

    Attributes:
        event_type: Dotted event name, e.g. ``project.created``.
        payload: Event-specific data. Must be JSON-friendly where possible.
        timestamp: Creation time (UTC).
        correlation_id: Identifier linking related events (e.g. one task lifecycle).
        source: Optional name of the publishing component.
    """

    event_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=_utc_now)
    correlation_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    source: str | None = None
