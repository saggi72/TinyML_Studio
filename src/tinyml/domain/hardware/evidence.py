"""Verification evidence metadata."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Evidence:
    """Provenance for a verified value.

    Evidence is optional per field, but important fields (RAM, flash, frequency, FPU,
    architecture) must carry a verification status even when evidence is absent.
    """

    source_type: str
    source_name: str
    source_url: str | None = None
    document_reference: str | None = None
    document_version: str | None = None
    page_or_section: str | None = None
    verified_by: str | None = None
    verified_at: datetime | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.source_type, str) or not self.source_type.strip():
            raise ValueError("Evidence requires a non-empty source_type")
        if not isinstance(self.source_name, str) or not self.source_name.strip():
            raise ValueError("Evidence requires a non-empty source_name")

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_type": self.source_type,
            "source_name": self.source_name,
            "source_url": self.source_url,
            "document_reference": self.document_reference,
            "document_version": self.document_version,
            "page_or_section": self.page_or_section,
            "verified_by": self.verified_by,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Evidence:
        verified_at = data.get("verified_at")
        return cls(
            source_type=data["source_type"],
            source_name=data["source_name"],
            source_url=data.get("source_url"),
            document_reference=data.get("document_reference"),
            document_version=data.get("document_version"),
            page_or_section=data.get("page_or_section"),
            verified_by=data.get("verified_by"),
            verified_at=datetime.fromisoformat(verified_at) if verified_at else None,
            notes=data.get("notes", ""),
        )


@dataclass
class EvidenceBundle:
    """Collection of evidence entries attached to a profile."""

    entries: list[Evidence] = field(default_factory=list)

    def add(self, evidence: Evidence) -> None:
        self.entries.append(evidence)

    def to_list(self) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self.entries]

    @classmethod
    def from_list(cls, data: list[dict[str, Any]] | None) -> EvidenceBundle:
        return cls(entries=[Evidence.from_dict(e) for e in (data or [])])
