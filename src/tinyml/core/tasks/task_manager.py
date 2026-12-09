"""Background task manager built on ``QThreadPool``.

Rules enforced here:

- Task bodies never touch Qt widgets; they only call :class:`TaskContext` methods.
- All state transitions and events are emitted from the worker thread; the GUI event
  bridge re-emits them on the GUI thread through queued Qt signals.
- Cancellation is cooperative: a task that does not call ``check_cancelled`` cannot be
  forcibly stopped, and the manager does not pretend otherwise.
"""

from __future__ import annotations

import logging
import threading
from datetime import UTC, datetime

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.tasks.task import Task, TaskBody, TaskCancelledError, TaskContext
from tinyml.core.tasks.task_state import TaskState

logger = logging.getLogger(__name__)


class _TaskSignals(QObject):
    """Qt signals used to marshal worker-thread events."""

    started = pyqtSignal(str)
    progress = pyqtSignal(str, float, str)
    completed = pyqtSignal(str, object)
    failed = pyqtSignal(str, str)
    cancelled = pyqtSignal(str)


class _TaskRunnable(QRunnable):
    """Runnable wrapper executing a task body on a pool thread."""

    def __init__(self, task: Task, signals: _TaskSignals, event_bus: EventBus) -> None:
        super().__init__()
        self._task = task
        self._signals = signals
        self._event_bus = event_bus

    def run(self) -> None:  # noqa: D401 - QRunnable entry point
        task = self._task
        context = task.context
        assert context is not None, "Task context must be bound before scheduling"
        try:
            context.check_cancelled()
            task.state = TaskState.RUNNING
            task.started_at = datetime.now(UTC)
            self._signals.started.emit(task.task_id)
            self._event_bus.emit(
                EventType.TASK_STARTED,
                {"task_id": task.task_id, "task_name": task.task_name},
                correlation_id=task.task_id,
                source="task_manager",
            )

            result = task.body(context)

            task.result = result
            task.progress = 1.0
            task.state = TaskState.COMPLETED
            task.completed_at = datetime.now(UTC)
            self._signals.completed.emit(task.task_id, result)
            self._event_bus.emit(
                EventType.TASK_COMPLETED,
                {"task_id": task.task_id, "task_name": task.task_name},
                correlation_id=task.task_id,
                source="task_manager",
            )
        except TaskCancelledError:
            task.state = TaskState.CANCELLED
            task.completed_at = datetime.now(UTC)
            self._signals.cancelled.emit(task.task_id)
            self._event_bus.emit(
                EventType.TASK_CANCELLED,
                {"task_id": task.task_id, "task_name": task.task_name},
                correlation_id=task.task_id,
                source="task_manager",
            )
        except Exception as exc:  # noqa: BLE001 - task boundary, report as failure
            task.state = TaskState.FAILED
            task.error = str(exc)
            task.completed_at = datetime.now(UTC)
            logger.exception("Task failed", extra={"task_id": task.task_id})
            self._signals.failed.emit(task.task_id, str(exc))
            self._event_bus.emit(
                EventType.TASK_FAILED,
                {"task_id": task.task_id, "task_name": task.task_name, "error": str(exc)},
                correlation_id=task.task_id,
                source="task_manager",
            )


class TaskManager(QObject):
    """Submits tasks to a ``QThreadPool`` and tracks their lifecycle."""

    task_started = pyqtSignal(str)
    task_progress = pyqtSignal(str, float, str)
    task_completed = pyqtSignal(str, object)
    task_failed = pyqtSignal(str, str)
    task_cancelled = pyqtSignal(str)

    def __init__(
        self,
        event_bus: EventBus,
        max_threads: int = 4,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._event_bus = event_bus
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(max_threads)
        self._tasks: dict[str, Task] = {}
        self._cancel_events: dict[str, threading.Event] = {}
        self._signals = _TaskSignals(self)

        self._signals.started.connect(self.task_started)
        self._signals.progress.connect(self.task_progress)
        self._signals.completed.connect(self.task_completed)
        self._signals.failed.connect(self.task_failed)
        self._signals.cancelled.connect(self.task_cancelled)

    # -- public API -------------------------------------------------------

    def submit(self, task_type: str, task_name: str, body: TaskBody) -> Task:
        """Create a task and schedule it for execution."""
        task = Task(task_type=task_type, task_name=task_name, body=body)
        cancel_event = threading.Event()
        self._cancel_events[task.task_id] = cancel_event
        task.context = TaskContext(task.task_id, cancel_event)
        task.context._bind_progress(lambda p, m: self._on_progress(task, p, m))
        task.state = TaskState.QUEUED
        self._tasks[task.task_id] = task
        self._event_bus.emit(
            EventType.TASK_CREATED,
            {"task_id": task.task_id, "task_name": task.task_name},
            correlation_id=task.task_id,
            source="task_manager",
        )
        self._pool.start(_TaskRunnable(task, self._signals, self._event_bus))
        return task

    def cancel(self, task_id: str) -> bool:
        """Request cooperative cancellation. Returns ``False`` for unknown/terminal tasks."""
        task = self._tasks.get(task_id)
        if task is None or task.state.is_terminal:
            return False
        event = self._cancel_events.get(task_id)
        if event is not None:
            event.set()
        if task.state in (TaskState.CREATED, TaskState.QUEUED):
            task.state = TaskState.CANCELLED
            task.completed_at = datetime.now(UTC)
            self.task_cancelled.emit(task_id)
            self._event_bus.emit(
                EventType.TASK_CANCELLED,
                {"task_id": task_id, "task_name": task.task_name},
                correlation_id=task_id,
                source="task_manager",
            )
        else:
            task.state = TaskState.CANCEL_REQUESTED
            self._event_bus.emit(
                EventType.TASK_CANCEL_REQUESTED,
                {"task_id": task_id, "task_name": task.task_name},
                correlation_id=task_id,
                source="task_manager",
            )
        return True

    def get_task(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)

    def tasks(self) -> list[Task]:
        return list(self._tasks.values())

    def wait_for_done(self, timeout_ms: int = 10_000) -> bool:
        """Block until all pool tasks finish. Intended for tests and shutdown."""
        return self._pool.waitForDone(timeout_ms)

    # -- internals --------------------------------------------------------

    def _on_progress(self, task: Task, progress: float, message: str) -> None:
        task.progress = progress
        self._signals.progress.emit(task.task_id, progress, message)
        self._event_bus.emit(
            EventType.TASK_PROGRESS,
            {"task_id": task.task_id, "progress": progress, "message": message},
            correlation_id=task.task_id,
            source="task_manager",
        )
