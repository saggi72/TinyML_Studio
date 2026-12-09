"""Unit tests for the task manager."""

from __future__ import annotations

import time

import pytest
from PyQt6.QtWidgets import QApplication

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.tasks.task_manager import TaskManager
from tinyml.core.tasks.task_state import TaskState


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance() or QApplication([])
    return app


@pytest.fixture()
def manager(qapp: QApplication) -> TaskManager:
    return TaskManager(EventBus(), max_threads=2)


def _wait_until(predicate, timeout: float = 5.0) -> bool:  # noqa: ANN001
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_task_completes(manager: TaskManager) -> None:
    task = manager.submit("demo", "demo", lambda ctx: 42)

    assert _wait_until(lambda: task.state == TaskState.COMPLETED)
    assert task.result == 42
    assert task.progress == 1.0
    assert task.started_at is not None
    assert task.completed_at is not None


def test_task_failure_is_reported(manager: TaskManager) -> None:
    def failing(ctx) -> None:  # noqa: ANN001
        raise ValueError("expected failure")

    task = manager.submit("demo", "failing", failing)

    assert _wait_until(lambda: task.state == TaskState.FAILED)
    assert task.error == "expected failure"


def test_task_progress_is_tracked(manager: TaskManager) -> None:
    def body(ctx) -> None:  # noqa: ANN001
        for step in range(4):
            ctx.report_progress((step + 1) / 4, f"step {step}")

    task = manager.submit("demo", "progress", body)

    assert _wait_until(lambda: task.state == TaskState.COMPLETED)
    assert task.progress == 1.0


def test_task_cancellation_is_cooperative(manager: TaskManager) -> None:
    def body(ctx) -> None:  # noqa: ANN001
        for _ in range(200):
            ctx.check_cancelled()
            time.sleep(0.01)

    task = manager.submit("demo", "cancellable", body)
    assert _wait_until(lambda: task.state == TaskState.RUNNING)
    assert manager.cancel(task.task_id) is True

    assert _wait_until(lambda: task.state == TaskState.CANCELLED)


def test_cancel_unknown_task_returns_false(manager: TaskManager) -> None:
    assert manager.cancel("does-not-exist") is False


def test_task_events_are_published(qapp: QApplication) -> None:
    bus = EventBus()
    seen: list[str] = []
    bus.subscribe("*", lambda e: seen.append(e.event_type))
    manager = TaskManager(bus, max_threads=1)

    task = manager.submit("demo", "events", lambda ctx: None)
    assert _wait_until(lambda: task.state == TaskState.COMPLETED)

    assert EventType.TASK_CREATED in seen
    assert EventType.TASK_STARTED in seen
    assert EventType.TASK_COMPLETED in seen
