"""Format detection domain models and port."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class DetectionCategory(StrEnum):
    """Outcome category of format detection."""

    DETECTED = "DETECTED"
    AMBIGUOUS = "AMBIGUOUS"
    UNSUPPORTED = "UNSUPPORTED"
    CORRUPTED = "CORRUPTED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class DetectionEvidence:
    """One piece of evidence supporting a detection decision."""

    kind: str
    detail: str


@dataclass(frozen=True)
class FormatDetectionResult:
    """Result of detecting the format of one source file."""

    path: Path
    category: DetectionCategory
    format_id: str | None = None
    candidate_formats: tuple[str, ...] = ()
    evidence: tuple[DetectionEvidence, ...] = ()
    properties: dict = field(default_factory=dict)

    @property
    def is_detected(self) -> bool:
        return self.category == DetectionCategory.DETECTED and self.format_id is not None


class FormatDetectorPort(ABC):
    """Contract for format detection implementations."""

    @abstractmethod
    def detect(self, path: Path) -> FormatDetectionResult:
        """Detect the format of ``path`` without executing or fully reading it."""
