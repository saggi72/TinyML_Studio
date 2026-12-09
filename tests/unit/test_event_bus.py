"""Unit tests for the event bus."""

from __future__ import annotations

from tinyml.core.events.event import Event
from tinyml.core.events.event_bus import EventBus


def test_subscribe_and_publish() -> None:
    bus = EventBus()
    received: list[Event] = []
    bus.subscribe("demo.event", received.append)

    event = bus.emit("demo.event", {"value": 1})

    assert received == [event]
    assert received[0].payload == {"value": 1}
    assert received[0].correlation_id


def test_multiple_subscribers_all_receive() -> None:
    bus = EventBus()
    first: list[Event] = []
    second: list[Event] = []
    bus.subscribe("demo.event", first.append)
    bus.subscribe("demo.event", second.append)

    bus.emit("demo.event")

    assert len(first) == 1
    assert len(second) == 1


def test_wildcard_subscriber_receives_all_events() -> None:
    bus = EventBus()
    received: list[str] = []
    bus.subscribe("*", lambda e: received.append(e.event_type))

    bus.emit("a.event")
    bus.emit("b.event")

    assert received == ["a.event", "b.event"]


def test_unsubscribe_stops_delivery() -> None:
    bus = EventBus()
    received: list[Event] = []
    subscription = bus.subscribe("demo.event", received.append)

    bus.emit("demo.event")
    bus.unsubscribe(subscription)
    bus.emit("demo.event")

    assert len(received) == 1
    assert bus.subscriber_count("demo.event") == 0


def test_subscriber_exception_is_isolated() -> None:
    bus = EventBus()
    received: list[Event] = []

    def failing_subscriber(event: Event) -> None:
        raise RuntimeError("boom")

    bus.subscribe("demo.event", failing_subscriber)
    bus.subscribe("demo.event", received.append)

    bus.emit("demo.event")  # must not raise

    assert len(received) == 1


def test_event_ordering_preserved() -> None:
    bus = EventBus()
    received: list[int] = []
    bus.subscribe("demo.event", lambda e: received.append(e.payload["n"]))

    for n in range(10):
        bus.emit("demo.event", {"n": n})

    assert received == list(range(10))


def test_history_is_bounded() -> None:
    bus = EventBus(history_size=3)
    for n in range(5):
        bus.emit("demo.event", {"n": n})

    assert [e.payload["n"] for e in bus.history] == [2, 3, 4]
