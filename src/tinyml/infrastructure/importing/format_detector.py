"""File format detector.

Detection combines extension, limited content signature inspection and file
accessibility. It never executes files, never deserializes pickle, and never reads a whole
large file just to identify its format.
"""

from __future__ import annotations

import os
from pathlib import Path

from tinyml.domain.importing.detection import (
    DetectionCategory,
    DetectionEvidence,
    FormatDetectionResult,
    FormatDetectorPort,
)

#: Maximum bytes read for signature inspection.
SIGNATURE_BYTES = 512

#: Known format candidates by extension. A candidate is not necessarily supported:
#: support requires a registered reader adapter (M05).
EXTENSION_CANDIDATES: dict[str, str] = {
    ".csv": "csv",
    ".tsv": "tsv",
    ".xlsx": "excel",
    ".xls": "excel",
    ".json": "json",
    ".jsonl": "jsonl",
    ".ndjson": "jsonl",
    ".parquet": "parquet",
    ".npy": "npy",
    ".npz": "npy",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".bmp": "image",
    ".tif": "image",
    ".tiff": "image",
    ".blf": "can_blf",
    ".mf4": "mdf",
    ".mdf": "mdf",
}

#: Magic signatures: (prefix bytes, format_id).
SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "image"),
    (b"\xff\xd8\xff", "image"),
    (b"BM", "image"),
    (b"II*\x00", "image"),
    (b"MM\x00*", "image"),
    (b"PAR1", "parquet"),
    (b"\x93NUMPY", "npy"),
    (b"PK\x03\x04", "zip_container"),
    (b"LOGG", "can_blf"),
)


class FileFormatDetector(FormatDetectorPort):
    """Detects source file formats with evidence.

    ``extra_candidates`` lets callers supply adapter capability information (format id
    per extension) without modifying the built-in candidate table.
    """

    def __init__(
        self,
        signature_bytes: int = SIGNATURE_BYTES,
        extra_candidates: dict[str, str] | None = None,
    ) -> None:
        self._signature_bytes = signature_bytes
        self._candidates = dict(EXTENSION_CANDIDATES)
        if extra_candidates:
            self._candidates.update(
                {ext.lower(): fmt for ext, fmt in extra_candidates.items()}
            )

    def detect(self, path: Path) -> FormatDetectionResult:
        evidence: list[DetectionEvidence] = []

        if not path.exists():
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.UNKNOWN,
                evidence=(DetectionEvidence("access", "file does not exist"),),
            )
        if not path.is_file():
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.UNKNOWN,
                evidence=(DetectionEvidence("access", "path is not a regular file"),),
            )
        try:
            size = path.stat().st_size
        except OSError as exc:
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.UNKNOWN,
                evidence=(DetectionEvidence("access", f"cannot stat file: {exc}"),),
            )
        if not os.access(path, os.R_OK):
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.UNKNOWN,
                evidence=(DetectionEvidence("access", "file is not readable"),),
            )

        evidence.append(DetectionEvidence("size", f"{size} bytes"))
        if size == 0:
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.CORRUPTED,
                evidence=tuple(evidence) + (DetectionEvidence("content", "file is empty"),),
                properties={"size_bytes": 0},
            )

        try:
            with path.open("rb") as handle:
                head = handle.read(self._signature_bytes)
        except OSError as exc:
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.UNKNOWN,
                evidence=tuple(evidence)
                + (DetectionEvidence("access", f"cannot read file: {exc}"),),
            )

        signature_format = self._match_signature(head)
        extension = path.suffix.lower()
        extension_format = self._candidates.get(extension)

        if extension:
            evidence.append(
                DetectionEvidence(
                    "extension", f"{extension} -> {extension_format or 'unknown'}"
                )
            )
        else:
            evidence.append(DetectionEvidence("extension", "no extension"))

        if signature_format is not None:
            evidence.append(DetectionEvidence("signature", f"matched {signature_format}"))

        # Extension/signature mismatch is reported before the binary-text heuristic so the
        # user sees both candidates instead of a generic corruption verdict.
        if (
            signature_format is not None
            and extension_format is not None
            and signature_format != extension_format
        ):
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.AMBIGUOUS,
                candidate_formats=tuple(sorted({extension_format, signature_format})),
                evidence=tuple(evidence)
                + (
                    DetectionEvidence(
                        "mismatch",
                        f"extension suggests {extension_format}, signature suggests "
                        f"{signature_format}",
                    ),
                ),
                properties={"size_bytes": size},
            )

        # Binary content with a text extension is a mismatch.
        if extension_format in ("csv", "tsv", "json", "jsonl") and b"\x00" in head:
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.CORRUPTED,
                candidate_formats=(extension_format,),
                evidence=tuple(evidence)
                + (DetectionEvidence("content", "binary content with text extension"),),
                properties={"size_bytes": size},
            )

        if signature_format is not None and extension_format is not None:
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.DETECTED,
                format_id=extension_format,
                candidate_formats=(extension_format,),
                evidence=tuple(evidence),
                properties={"size_bytes": size},
            )

        if signature_format is not None:
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.DETECTED,
                format_id=signature_format,
                candidate_formats=(signature_format,),
                evidence=tuple(evidence),
                properties={"size_bytes": size},
            )

        if extension_format is not None:
            return FormatDetectionResult(
                path=path,
                category=DetectionCategory.DETECTED,
                format_id=extension_format,
                candidate_formats=(extension_format,),
                evidence=tuple(evidence),
                properties={"size_bytes": size},
            )

        return FormatDetectionResult(
            path=path,
            category=DetectionCategory.UNSUPPORTED,
            evidence=tuple(evidence) + (DetectionEvidence("extension", "no known candidate"),),
            properties={"size_bytes": size},
        )

    @staticmethod
    def _match_signature(head: bytes) -> str | None:
        for prefix, format_id in SIGNATURES:
            if head.startswith(prefix):
                return format_id
        return None
