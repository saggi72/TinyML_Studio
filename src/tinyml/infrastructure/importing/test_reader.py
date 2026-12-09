"""TEST_ONLY data reader.

This reader exists solely to exercise the import engine in tests. It is **never**
registered in the application bootstrap and must never be presented as a production
format reader.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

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

TEST_FORMAT_ID = "test_only"


class TestOnlyReader(DataReader):
    """TEST_ONLY reader: treats each non-empty line as one string column row."""

    #: Prevent pytest from collecting this class as a test suite.
    __test__ = False

    format_id = TEST_FORMAT_ID
    supported_extensions = (".testdata",)
    reader_version = "0.0.1-test"

    def __init__(self, *, fail_on_read: bool = False) -> None:
        self._fail_on_read = fail_on_read

    def inspect(self, request: InspectRequest) -> InspectResult:
        return InspectResult(
            path=request.path,
            format_id=self.format_id,
            size_bytes=request.path.stat().st_size,
            properties={"test_only": True},
        )

    def preview(self, request: PreviewRequest) -> PreviewResult:
        lines = self._lines(request.path)
        sample = lines[: request.max_rows]
        return PreviewResult(
            path=request.path,
            columns=("value",),
            rows=tuple((line,) for line in sample),
            truncated=len(lines) > len(sample),
        )

    def read(
        self,
        request: ReadRequest,
        *,
        check_cancelled: Callable[[], None] | None = None,
    ) -> Iterator[ReadBatch]:
        if self._fail_on_read:
            raise RuntimeError("TEST_ONLY reader failure injected")
        lines = self._lines(request.path)
        chunk = max(1, request.chunk_size)
        for start in range(0, len(lines), chunk):
            if check_cancelled is not None:
                check_cancelled()
            rows = tuple((line,) for line in lines[start : start + chunk])
            yield ReadBatch(columns=("value",), rows=rows)

    def get_schema(self, request: SchemaRequest) -> DatasetSchema:
        return DatasetSchema(columns=[DatasetColumn("value", ColumnDataType.STRING)])

    @staticmethod
    def _lines(path: Path) -> list[str]:
        return [line for line in path.read_text(encoding="utf-8").splitlines() if line]
