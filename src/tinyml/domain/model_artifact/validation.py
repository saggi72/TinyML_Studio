"""Model validation results and structured contract issues."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ValidationType(StrEnum):
    """Kind of validation performed."""

    STRUCTURE = "STRUCTURE"
    CHECKSUM = "CHECKSUM"
    INPUT_SCHEMA = "INPUT_SCHEMA"
    OUTPUT_SCHEMA = "OUTPUT_SCHEMA"
    PREPROCESSING = "PREPROCESSING"
    NUMERICAL = "NUMERICAL"
    FORMAT = "FORMAT"
    DEPLOYMENT_CONTRACT = "DEPLOYMENT_CONTRACT"


class ValidationStatus(StrEnum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    WARNING = "WARNING"
    NOT_VERIFIED = "NOT_VERIFIED"


class IssueSeverity(StrEnum):
    CRITICAL = "CRITICAL"
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass(frozen=True)
class ContractIssue:
    """Structured validation issue for contracts and schemas."""

    error_code: str
    severity: IssueSeverity
    field_path: str
    message: str
    expected: Any = None
    actual: Any = None
    suggested_resolution: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "error_code": self.error_code,
            "severity": self.severity.value,
            "field_path": self.field_path,
            "message": self.message,
            "expected": self.expected,
            "actual": self.actual,
            "suggested_resolution": self.suggested_resolution,
        }


@dataclass
class ModelValidationResult:
    """Outcome of one validation run."""

    model_id: str
    validation_type: ValidationType
    status: ValidationStatus
    validation_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    metrics: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    issues: list[ContractIssue] = field(default_factory=list)
    test_vector_reference: str | None = None
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.model_id, str) or not self.model_id.strip():
            raise ValueError("ModelValidationResult requires a non-empty model_id")

    def to_dict(self) -> dict[str, Any]:
        return {
            "validation_id": self.validation_id,
            "model_id": self.model_id,
            "validation_type": self.validation_type.value,
            "status": self.status.value,
            "metrics": self.metrics,
            "warnings": self.warnings,
            "errors": self.errors,
            "issues": [i.to_dict() for i in self.issues],
            "test_vector_reference": self.test_vector_reference,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelValidationResult:
        return cls(
            validation_id=data["validation_id"],
            model_id=data["model_id"],
            validation_type=ValidationType(data["validation_type"]),
            status=ValidationStatus(data["status"]),
            metrics=data.get("metrics", {}),
            warnings=list(data.get("warnings", [])),
            errors=list(data.get("errors", [])),
            issues=[
                ContractIssue(
                    error_code=i["error_code"],
                    severity=IssueSeverity(i["severity"]),
                    field_path=i["field_path"],
                    message=i["message"],
                    expected=i.get("expected"),
                    actual=i.get("actual"),
                    suggested_resolution=i.get("suggested_resolution", ""),
                )
                for i in data.get("issues", [])
            ],
            test_vector_reference=data.get("test_vector_reference"),
            created_at=datetime.fromisoformat(data["created_at"]),
        )
