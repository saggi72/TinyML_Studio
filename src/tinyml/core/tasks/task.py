"""Task definition and execution context."""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from tinyml.core.tasks.task_state import TaskState


def _utc_now() -> datetime:
    return datetime.now(UTC)


class TaskCancelledError(Exception):
    """Raised inside a task body when cancellation was requested and honoured."""


class TaskContext:
    """Handle passed to a task body for progress reporting and cooperative cancellation."""

    def __init__(self, task_id: str, cancel_event: threading.Event) -> None:
        self.task_id = task_id
        self._cancel_event = cancel_event
        self._progress_callback: Callable[[float, str], None] | None = None

    # -- cancellation -----------------------------------------------------

    @property
    def cancel_requested(self) -> bool:
        return self._cancel_event.is_set()

    def check_cancelled(self) -> None:
        """Raise :class:`TaskCancelledError` when cancellation was requested."""
        if self._cancel_event.is_set():
            raise TaskCancelledError(f"Task {self.task_id} was cancelled")

    # -- progress ---------------------------------------------------------

    def _bind_progress(self, callback: Callable[[float, str], None]) -> None:
        self._progress_callback = callback

    def report_progress(self, progress: float, message: str = "") -> None:
        """Report progress in ``[0.0, 1.0]``. Values are clamped."""
        clamped = min(max(progress, 0.0), 1.0)
        if self._progress_callback is not None:
            self._progress_callback(clamped, message)


TaskBody = Callable[[TaskContext], Any]


@dataclass
class Task:
    """A unit of background work.

    Attributes:
        task_id: Unique identifier.
        task_type: Category used for routing/UI grouping (e.g. ``"demo"``).
        task_name: Human readable name.
        body: Callable executed on a worker thread; receives a :class:`TaskContext`.
        context: Execution context bound by the task manager before scheduling.
        state: Current lifecycle state.
        progress: Last reported progress in ``[0.0, 1.0]``.
        result: Return value of ``body`` after successful completion.
        error: Error message after failure.
    """

    task_type: str
    task_name: str
    body: TaskBody
    task_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    context: TaskContext | None = field(default=None, repr=False)
    state: TaskState = TaskState.CREATED
    progress: float = 0.0
    result: Any = None
    error: str | None = None
    created_at: datetime = field(default_factory=_utc_now)
    started_at: datetime | None = None
    completed_at: datetime | None = None
