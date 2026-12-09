"""DataReader port: format-independent reader contract.

The port is framework-free: no Pandas, no PyQt6, no SQLAlchemy. Readers return normalized
results (``ReadBatch``) so the application layer never depends on a specific dataframe
library. Streaming is supported through ``read()`` batches.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tinyml.domain.dataset.schema import DatasetSchema


@dataclass(frozen=True)
class InspectRequest:
    """Input for :meth:`DataReader.inspect`."""

    path: Path


@dataclass(frozen=True)
class InspectResult:
    """Detected properties of a source file."""

    path: Path
    format_id: str
    size_bytes: int
    properties: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PreviewRequest:
    """Input for :meth:`DataReader.preview`."""

    path: Path
    max_rows: int = 10


@dataclass(frozen=True)
class PreviewResult:
    """A small, human-readable sample of the source data."""

    path: Path
    columns: tuple[str, ...] = ()
    rows: tuple[tuple[Any, ...], ...] = ()
    truncated: bool = False


@dataclass(frozen=True)
class ReadRequest:
    """Input for :meth:`DataReader.read`."""

    path: Path
    chunk_size: int = 1000
    options: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ReadBatch:
    """One normalized batch of rows."""

    columns: tuple[str, ...]
    rows: tuple[tuple[Any, ...], ...]

    def __post_init__(self) -> None:
        for row in self.rows:
            if len(row) != len(self.columns):
                raise ValueError(
                    f"Row width {len(row)} does not match column count {len(self.columns)}"
                )


@dataclass(frozen=True)
class SchemaRequest:
    """Input for :meth:`DataReader.get_schema`."""

    path: Path


class DataReader(ABC):
    """Format-independent reader contract.

    Implementations must:

    - Never modify source files.
    - Report the actual detected format and properties.
    - Support cancellation checkpoints for long-running operations.
    - Stream data through :meth:`read` batches rather than loading everything at once.
    """

    #: Unique format identifier, e.g. ``"csv"``.
    format_id: str = ""
    #: File extensions this reader handles (lowercase, with dot).
    supported_extensions: tuple[str, ...] = ()
    #: Reader implementation version.
    reader_version: str = "0.0.0"

    @abstractmethod
    def inspect(self, request: InspectRequest) -> InspectResult:
        """Inspect the source file and report its properties."""

    @abstractmethod
    def preview(self, request: PreviewRequest) -> PreviewResult:
        """Return a small sample of the source data."""

    @abstractmethod
    def read(
        self,
        request: ReadRequest,
        *,
        check_cancelled: Callable[[], None] | None = None,
    ) -> Iterator[ReadBatch]:
        """Yield normalized batches. ``check_cancelled`` is called between batches."""

    @abstractmethod
    def get_schema(self, request: SchemaRequest) -> DatasetSchema:
        """Return the dataset schema for the source file."""
