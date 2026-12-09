"""CSV time-series reader (Phase 02 M05, CSV subset).

Registers in the existing import adapter registry. CSV is untrusted input: size and row
limits are enforced, and malformed rows are reported rather than silently skipped.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from tinyml.core.exceptions import DatasetError
from tinyml.domain.dataset.schema import ColumnDataType, DatasetColumn, DatasetSchema
from tinyml.domain.importing.reader import (
    DataReader,
    InspectRequest,
    InspectResult,
    PreviewRequest,
    PreviewResult,
    ReadBatch,
    ReadRequest,
    SchemaRequest,
)

CSV_FORMAT_ID = "csv"

#: Hard limits for untrusted CSV input.
MAX_FILE_BYTES = 512 * 1024 * 1024
MAX_ROWS = 10_000_000

#: Candidate delimiters, tried in order.
DELIMITERS = (",", ";", "\t")


@dataclass(frozen=True)
class CsvInspection:
    """Detected CSV properties."""

    delimiter: str
    has_header: bool
    columns: tuple[str, ...]
    row_count: int
    encoding: str
    timestamp_column: str | None = None
    label_column: str | None = None
    group_column: str | None = None
    sample_rate_hz: float | None = None
    jitter_seconds: float | None = None


def _detect_encoding(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    return "utf-8"


def _detect_delimiter(sample: str) -> str:
    """Pick the delimiter that yields the most consistent column count."""
    best = ","
    best_score = -1
    for delimiter in DELIMITERS:
        lines = [line for line in sample.splitlines() if line.strip()][:20]
        if not lines:
            continue
        counts = [len(line.split(delimiter)) for line in lines]
        if not counts or counts[0] < 2:
            continue
        consistency = counts.count(counts[0]) / len(counts)
        score = consistency * counts[0]
        if score > best_score:
            best_score = score
            best = delimiter
    return best


def _derive_sample_rate(
    timestamps: list[float],
) -> tuple[float | None, float | None]:
    """Derive sample rate from timestamps and report jitter (max deviation)."""
    if len(timestamps) < 3:
        return None, None
    deltas = [b - a for a, b in zip(timestamps, timestamps[1:], strict=False)]
    positive = [d for d in deltas if d > 0]
    if not positive:
        return None, None
    mean_delta = sum(positive) / len(positive)
    if mean_delta <= 0:
        return None, None
    jitter = max(abs(d - mean_delta) for d in positive)
    return 1.0 / mean_delta, jitter


class CsvReader(DataReader):
    """CSV time-series reader for the import engine."""

    format_id = CSV_FORMAT_ID
    supported_extensions = (".csv",)
    reader_version = "1.0.0"

    def __init__(
        self,
        *,
        timestamp_column: str | None = None,
        label_column: str | None = None,
        group_column: str | None = None,
        sample_rate_hz: float | None = None,
        max_rows: int = MAX_ROWS,
    ) -> None:
        self._timestamp_column = timestamp_column
        self._label_column = label_column
        self._group_column = group_column
        self._sample_rate_hz = sample_rate_hz
        self._max_rows = max_rows

    # -- inspection -------------------------------------------------------

    def _read_raw(self, path: Path) -> tuple[str, str]:
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            raise DatasetError(
                f"CSV file exceeds the {MAX_FILE_BYTES} byte limit",
                code="CSV_FILE_TOO_LARGE",
                context={"size": size},
            )
        raw = path.read_bytes()
        encoding = _detect_encoding(raw)
        return raw.decode(encoding), encoding

    def inspect_csv(self, path: Path) -> CsvInspection:
        text, encoding = self._read_raw(path)
        delimiter = _detect_delimiter(text[:8192])
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        rows = list(reader)
        if not rows:
            raise DatasetError("CSV file is empty", code="CSV_EMPTY")
        header = rows[0]
        data_rows = rows[1:]
        if len(data_rows) > self._max_rows:
            raise DatasetError(
                f"CSV exceeds the {self._max_rows} row limit",
                code="CSV_TOO_MANY_ROWS",
                context={"rows": len(data_rows)},
            )

        timestamp_column = self._timestamp_column
        sample_rate = self._sample_rate_hz
        jitter = None
        if timestamp_column is not None and timestamp_column in header:
            index = header.index(timestamp_column)
            timestamps = []
            for row in data_rows:
                if len(row) > index:
                    try:
                        timestamps.append(float(row[index]))
                    except ValueError:
                        continue
            derived_rate, jitter = _derive_sample_rate(timestamps)
            if sample_rate is None:
                sample_rate = derived_rate

        return CsvInspection(
            delimiter=delimiter,
            has_header=True,
            columns=tuple(header),
            row_count=len(data_rows),
            encoding=encoding,
            timestamp_column=timestamp_column,
            label_column=self._label_column,
            group_column=self._group_column,
            sample_rate_hz=sample_rate,
            jitter_seconds=jitter,
        )

    def inspect(self, request: InspectRequest) -> InspectResult:
        inspection = self.inspect_csv(request.path)
        return InspectResult(
            path=request.path,
            format_id=self.format_id,
            size_bytes=request.path.stat().st_size,
            properties={
                "delimiter": inspection.delimiter,
                "columns": list(inspection.columns),
                "row_count": inspection.row_count,
                "encoding": inspection.encoding,
                "sample_rate_hz": inspection.sample_rate_hz,
                "jitter_seconds": inspection.jitter_seconds,
            },
        )

    # -- preview ----------------------------------------------------------

    def preview(self, request: PreviewRequest) -> PreviewResult:
        text, _encoding = self._read_raw(request.path)
        delimiter = _detect_delimiter(text[:8192])
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        rows = list(reader)
        header = tuple(rows[0]) if rows else ()
        data = rows[1 : 1 + request.max_rows]
        return PreviewResult(
            path=request.path,
            columns=header,
            rows=tuple(tuple(row) for row in data),
            truncated=len(rows) - 1 > request.max_rows,
        )

    # -- read -------------------------------------------------------------

    def read(
        self,
        request: ReadRequest,
        *,
        check_cancelled: Callable[[], None] | None = None,
    ) -> Iterator[ReadBatch]:
        text, _encoding = self._read_raw(request.path)
        delimiter = _detect_delimiter(text[:8192])
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        header = next(reader, None)
        if header is None:
            return
        columns = tuple(header)
        chunk: list[tuple[str, ...]] = []
        chunk_size = max(1, request.chunk_size)
        for row_count, row in enumerate(reader):
            if check_cancelled is not None:
                check_cancelled()
            if len(row) != len(columns):
                raise DatasetError(
                    f"Malformed CSV row {row_count + 1}: expected {len(columns)} fields, "
                    f"got {len(row)}",
                    code="CSV_MALFORMED_ROW",
                    context={"row": row_count + 1},
                )
            chunk.append(tuple(row))
            if row_count + 1 > self._max_rows:
                raise DatasetError(
                    f"CSV exceeds the {self._max_rows} row limit",
                    code="CSV_TOO_MANY_ROWS",
                )
            if len(chunk) >= chunk_size:
                yield ReadBatch(columns=columns, rows=tuple(chunk))
                chunk = []
        if chunk:
            yield ReadBatch(columns=columns, rows=tuple(chunk))

    # -- schema -----------------------------------------------------------

    def get_schema(self, request: SchemaRequest) -> DatasetSchema:
        inspection = self.inspect_csv(request.path)
        columns: list[DatasetColumn] = []
        for name in inspection.columns:
            if name == inspection.timestamp_column:
                columns.append(DatasetColumn(name, ColumnDataType.DATETIME, role="timestamp"))
            elif name == inspection.label_column:
                columns.append(DatasetColumn(name, ColumnDataType.CATEGORY, role="target"))
            elif name == inspection.group_column:
                columns.append(DatasetColumn(name, ColumnDataType.CATEGORY, role="id"))
            else:
                columns.append(DatasetColumn(name, ColumnDataType.FLOAT, role="feature"))
        return DatasetSchema(columns=columns)
