"""Generic result type for operations that report success or failure without raising."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Result[T]:
    """Immutable success/failure container."""

    ok: bool
    value: T | None = None
    error: str | None = None

    @classmethod
    def success(cls, value: T) -> Result[T]:
        return cls(ok=True, value=value)

    @classmethod
    def failure(cls, error: str) -> Result[T]:
        return cls(ok=False, error=error)

    def unwrap(self) -> T:
        """Return the value or raise ``ValueError`` when the result is a failure."""
        if not self.ok or self.value is None:
            raise ValueError(self.error or "Result has no value")
        return self.value
