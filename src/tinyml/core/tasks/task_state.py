"""Task lifecycle states."""

from __future__ import annotations

from enum import StrEnum


class TaskState(StrEnum):
    """State machine of a background task.

    Transitions::

        CREATED -> QUEUED -> RUNNING -> COMPLETED
        CREATED -> QUEUED -> RUNNING -> FAILED
        CREATED -> QUEUED -> RUNNING -> CANCEL_REQUESTED -> CANCELLED
        CREATED -> QUEUED -> CANCEL_REQUESTED -> CANCELLED   (cancelled before start)
    """

    CREATED = "CREATED"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"

    @property
    def is_terminal(self) -> bool:
        return self in (TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED)
