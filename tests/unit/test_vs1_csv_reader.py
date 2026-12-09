"""Unit tests for the CSV reader (VS1-A, Phase 02 M05 subset)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.core.exceptions import DatasetError
from tinyml.domain.importing.reader import (
    InspectRequest,
    PreviewRequest,
    ReadRequest,
    SchemaRequest,
)
from tinyml.infrastructure.importing.readers.csv_reader import CsvReader


def _csv(tmp_path: Path, content: str, name: str = "data.csv") -> Path:
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path


def _reader(**kwargs) -> CsvReader:  # noqa: ANN003
    return CsvReader(**kwargs)


# -- delimiter / encoding -----------------------------------------------------


def test_comma_delimiter(tmp_path: Path) -> None:
    path = _csv(tmp_path, "timestamp,a,b,label,session\n0.0,1,2,normal,0\n0.001,3,4,normal,0\n")

    inspection = _reader().inspect_csv(path)

    assert inspection.delimiter == ","
    assert inspection.columns == ("timestamp", "a", "b", "label", "session")


def test_semicolon_delimiter(tmp_path: Path) -> None:
    path = _csv(tmp_path, "a;b;label\n1;2;normal\n3;4;normal\n")

    inspection = _reader().inspect_csv(path)

    assert inspection.delimiter == ";"


def test_tab_delimiter(tmp_path: Path) -> None:
    path = _csv(tmp_path, "a\tb\tlabel\n1\t2\tnormal\n3\t4\tnormal\n")

    inspection = _reader().inspect_csv(path)

    assert inspection.delimiter == "\t"


def test_utf8_bom(tmp_path: Path) -> None:
    path = tmp_path / "bom.csv"
    path.write_bytes("\ufeffa,b,label\n1,2,normal\n".encode("utf-8"))

    inspection = _reader().inspect_csv(path)

    assert inspection.encoding == "utf-8-sig"
    assert inspection.columns[0] == "a"


# -- sample rate / jitter -----------------------------------------------------


def test_sample_rate_derived_from_timestamps(tmp_path: Path) -> None:
    rows = ["timestamp,a,label,session"]
    for i in range(10):
        rows.append(f"{i / 1000.0:.6f},{i},normal,0")
    path = _csv(tmp_path, "\n".join(rows) + "\n")

    inspection = _reader(timestamp_column="timestamp").inspect_csv(path)

    assert inspection.sample_rate_hz == pytest.approx(1000.0, rel=0.01)
    assert inspection.jitter_seconds is not None


def test_explicit_sample_rate_wins(tmp_path: Path) -> None:
    rows = ["timestamp,a,label,session"]
    for i in range(10):
        rows.append(f"{i / 500.0:.6f},{i},normal,0")
    path = _csv(tmp_path, "\n".join(rows) + "\n")

    inspection = _reader(timestamp_column="timestamp", sample_rate_hz=2000.0).inspect_csv(path)

    assert inspection.sample_rate_hz == 2000.0


# -- limits / errors ----------------------------------------------------------


def test_row_limit_enforced(tmp_path: Path) -> None:
    rows = ["a,b,label"] + [f"{i},{i},normal" for i in range(20)]
    path = _csv(tmp_path, "\n".join(rows) + "\n")

    with pytest.raises(DatasetError, match="row limit"):
        _reader(max_rows=10).inspect_csv(path)


def test_empty_file_rejected(tmp_path: Path) -> None:
    path = _csv(tmp_path, "")

    with pytest.raises(DatasetError, match="empty"):
        _reader().inspect_csv(path)


def test_malformed_row_rejected(tmp_path: Path) -> None:
    path = _csv(tmp_path, "a,b,label\n1,2,normal\n3,4\n")

    with pytest.raises(DatasetError, match="Malformed CSV row"):
        list(_reader().read(ReadRequest(path=path)))


# -- reader interface ---------------------------------------------------------


def test_inspect_returns_properties(tmp_path: Path) -> None:
    path = _csv(tmp_path, "a,b,label\n1,2,normal\n3,4,normal\n")

    result = _reader().inspect(InspectRequest(path=path))

    assert result.format_id == "csv"
    assert result.properties["row_count"] == 2


def test_preview(tmp_path: Path) -> None:
    path = _csv(tmp_path, "a,b,label\n1,2,normal\n3,4,normal\n5,6,fault\n")

    preview = _reader().preview(PreviewRequest(path=path, max_rows=2))

    assert preview.columns == ("a", "b", "label")
    assert len(preview.rows) == 2
    assert preview.truncated is True


def test_read_chunks(tmp_path: Path) -> None:
    rows = ["a,b,label"] + [f"{i},{i},normal" for i in range(10)]
    path = _csv(tmp_path, "\n".join(rows) + "\n")

    batches = list(_reader().read(ReadRequest(path=path, chunk_size=3)))

    assert len(batches) == 4  # 3 + 3 + 3 + 1
    assert sum(len(b.rows) for b in batches) == 10


def test_read_cancellation(tmp_path: Path) -> None:
    rows = ["a,b,label"] + [f"{i},{i},normal" for i in range(100)]
    path = _csv(tmp_path, "\n".join(rows) + "\n")

    def cancel() -> None:
        raise RuntimeError("cancelled")

    with pytest.raises(RuntimeError, match="cancelled"):
        list(_reader().read(ReadRequest(path=path, chunk_size=10), check_cancelled=cancel))


def test_schema_roles(tmp_path: Path) -> None:
    path = _csv(tmp_path, "timestamp,a,label,session\n0.0,1,normal,0\n0.001,2,normal,0\n")

    schema = _reader(
        timestamp_column="timestamp", label_column="label", group_column="session"
    ).get_schema(SchemaRequest(path=path))

    roles = {c.name: str(c.role) for c in schema.columns}
    assert roles["timestamp"] == "timestamp"
    assert roles["label"] == "target"
    assert roles["session"] == "id"
    assert roles["a"] == "feature"
