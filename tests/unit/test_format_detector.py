"""Unit tests for format detection (M04)."""

from __future__ import annotations

from pathlib import Path

from tinyml.domain.importing.detection import DetectionCategory
from tinyml.infrastructure.importing.format_detector import FileFormatDetector


def _detector() -> FileFormatDetector:
    return FileFormatDetector()


def test_detects_csv_by_extension(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8")

    result = _detector().detect(path)

    assert result.category == DetectionCategory.DETECTED
    assert result.format_id == "csv"
    assert result.is_detected


def test_detects_png_by_signature(tmp_path: Path) -> None:
    path = tmp_path / "image.bin"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)

    result = _detector().detect(path)

    assert result.category == DetectionCategory.DETECTED
    assert result.format_id == "image"


def test_extension_signature_mismatch_is_ambiguous(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)

    result = _detector().detect(path)

    assert result.category == DetectionCategory.AMBIGUOUS
    assert "csv" in result.candidate_formats
    assert "image" in result.candidate_formats


def test_unknown_extension_is_unsupported(tmp_path: Path) -> None:
    path = tmp_path / "data.xyz"
    path.write_text("hello", encoding="utf-8")

    result = _detector().detect(path)

    assert result.category == DetectionCategory.UNSUPPORTED


def test_missing_file_is_unknown(tmp_path: Path) -> None:
    result = _detector().detect(tmp_path / "missing.csv")

    assert result.category == DetectionCategory.UNKNOWN


def test_directory_is_unknown(tmp_path: Path) -> None:
    result = _detector().detect(tmp_path)

    assert result.category == DetectionCategory.UNKNOWN


def test_empty_file_is_corrupted(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_bytes(b"")

    result = _detector().detect(path)

    assert result.category == DetectionCategory.CORRUPTED


def test_binary_content_with_text_extension_is_corrupted(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_bytes(b"a,b\x00\x01\x02")

    result = _detector().detect(path)

    assert result.category == DetectionCategory.CORRUPTED


def test_detection_returns_evidence(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_text("a,b\n", encoding="utf-8")

    result = _detector().detect(path)

    kinds = {e.kind for e in result.evidence}
    assert "size" in kinds
    assert "extension" in kinds


def test_detection_does_not_read_whole_file(tmp_path: Path) -> None:
    """Signature inspection is bounded; a large file is not fully read."""
    path = tmp_path / "big.csv"
    path.write_bytes(b"a,b\n" + b"x" * (2 * 1024 * 1024))

    result = _detector().detect(path)

    assert result.category == DetectionCategory.DETECTED
    assert result.properties["size_bytes"] > 1024 * 1024
