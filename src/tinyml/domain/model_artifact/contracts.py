"""Preprocessing and postprocessing contracts.

A preprocessing contract guarantees that inference-time input has the same semantics as
training/evaluation data. Operations must carry their parameters — a bare operation name
is never sufficient.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from tinyml.domain.model_artifact.schemas import DType, ModelInputSchema, ModelOutputSchema


def _utc_now() -> datetime:
    return datetime.now(UTC)


class OperationType(StrEnum):
    """Supported preprocessing operation kinds."""

    NORMALIZATION = "NORMALIZATION"
    STANDARDIZATION = "STANDARDIZATION"
    MIN_MAX_SCALING = "MIN_MAX_SCALING"
    FEATURE_SELECTION = "FEATURE_SELECTION"
    RESHAPING = "RESHAPING"
    WINDOWING = "WINDOWING"
    FILTERING = "FILTERING"
    FFT = "FFT"
    RMS = "RMS"
    ENCODING = "ENCODING"
    IMAGE_RESIZE = "IMAGE_RESIZE"
    COLOR_CONVERSION = "COLOR_CONVERSION"
    CUSTOM = "CUSTOM"


class PostprocessingType(StrEnum):
    """Supported postprocessing operation kinds."""

    ARGMAX = "ARGMAX"
    THRESHOLD = "THRESHOLD"
    DEQUANTIZATION = "DEQUANTIZATION"
    SOFTMAX = "SOFTMAX"
    BOUNDING_BOX_DECODE = "BOUNDING_BOX_DECODE"
    LABEL_MAPPING = "LABEL_MAPPING"
    OUTPUT_SCALING = "OUTPUT_SCALING"
    CUSTOM = "CUSTOM"


#: Parameters each operation type must provide. Missing parameters are a validation error.
REQUIRED_PARAMETERS: dict[OperationType, tuple[str, ...]] = {
    OperationType.STANDARDIZATION: ("mean", "std"),
    OperationType.MIN_MAX_SCALING: ("minimum", "maximum", "output_range"),
    OperationType.WINDOWING: ("window_size", "stride", "padding"),
    OperationType.FFT: ("transform_length", "normalization"),
    OperationType.NORMALIZATION: ("mean", "std"),
    OperationType.IMAGE_RESIZE: (
        "input_width",
        "input_height",
        "output_width",
        "output_height",
        "interpolation",
    ),
    OperationType.COLOR_CONVERSION: ("source_space", "target_space", "channel_order"),
    OperationType.FEATURE_SELECTION: ("indices",),
    OperationType.RESHAPING: ("target_shape",),
    OperationType.FILTERING: ("filter_type", "parameters"),
    OperationType.RMS: ("window_size",),
    OperationType.ENCODING: ("scheme",),
}


@dataclass(frozen=True)
class PreprocessingOperation:
    """One preprocessing step with explicit parameters."""

    operation_id: str
    operation_type: OperationType
    input_shape: tuple[int, ...] = ()
    output_shape: tuple[int, ...] = ()
    parameters: dict[str, Any] = field(default_factory=dict)
    dtype: DType | None = None
    implementation_reference: str | None = None
    version: str = "1"

    def __post_init__(self) -> None:
        if not isinstance(self.operation_id, str) or not self.operation_id.strip():
            raise ValueError("PreprocessingOperation requires a non-empty operation_id")

    @property
    def missing_parameters(self) -> tuple[str, ...]:
        required = REQUIRED_PARAMETERS.get(self.operation_type, ())
        return tuple(p for p in required if p not in self.parameters)

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "operation_type": self.operation_type.value,
            "input_shape": list(self.input_shape),
            "output_shape": list(self.output_shape),
            "parameters": self.parameters,
            "dtype": self.dtype.value if self.dtype else None,
            "implementation_reference": self.implementation_reference,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PreprocessingOperation:
        dtype = data.get("dtype")
        return cls(
            operation_id=data["operation_id"],
            operation_type=OperationType(data["operation_type"]),
            input_shape=tuple(data.get("input_shape", [])),
            output_shape=tuple(data.get("output_shape", [])),
            parameters=data.get("parameters", {}),
            dtype=DType(dtype) if dtype else None,
            implementation_reference=data.get("implementation_reference"),
            version=data.get("version", "1"),
        )


@dataclass(frozen=True)
class PostprocessingOperation:
    """One postprocessing step."""

    operation_id: str
    operation_type: PostprocessingType
    parameters: dict[str, Any] = field(default_factory=dict)
    input_shape: tuple[int, ...] = ()
    output_shape: tuple[int, ...] = ()
    implementation_reference: str | None = None
    version: str = "1"

    def __post_init__(self) -> None:
        if not isinstance(self.operation_id, str) or not self.operation_id.strip():
            raise ValueError("PostprocessingOperation requires a non-empty operation_id")

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "operation_type": self.operation_type.value,
            "parameters": self.parameters,
            "input_shape": list(self.input_shape),
            "output_shape": list(self.output_shape),
            "implementation_reference": self.implementation_reference,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PostprocessingOperation:
        return cls(
            operation_id=data["operation_id"],
            operation_type=PostprocessingType(data["operation_type"]),
            parameters=data.get("parameters", {}),
            input_shape=tuple(data.get("input_shape", [])),
            output_shape=tuple(data.get("output_shape", [])),
            implementation_reference=data.get("implementation_reference"),
            version=data.get("version", "1"),
        )


@dataclass
class PreprocessingContract:
    """Ordered preprocessing pipeline bound to a model input."""

    contract_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    version: int = 1
    input_schema: ModelInputSchema | None = None
    operations: list[PreprocessingOperation] = field(default_factory=list)
    output_schema: ModelInputSchema | None = None
    implementation_type: str = "python"
    source_reference: str | None = None
    checksum: str | None = None
    validation_status: str = "NOT_VERIFIED"
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.contract_id, str) or not self.contract_id.strip():
            raise ValueError("PreprocessingContract requires a non-empty contract_id")
        if self.version < 1:
            raise ValueError("PreprocessingContract version must be >= 1")

    @property
    def ordering(self) -> tuple[str, ...]:
        return tuple(op.operation_id for op in self.operations)

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_id": self.contract_id,
            "version": self.version,
            "input_schema": self.input_schema.to_dict() if self.input_schema else None,
            "operations": [op.to_dict() for op in self.operations],
            "output_schema": self.output_schema.to_dict() if self.output_schema else None,
            "implementation_type": self.implementation_type,
            "source_reference": self.source_reference,
            "checksum": self.checksum,
            "validation_status": self.validation_status,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PreprocessingContract:
        return cls(
            contract_id=data["contract_id"],
            version=int(data.get("version", 1)),
            input_schema=(
                ModelInputSchema.from_dict(data["input_schema"])
                if data.get("input_schema")
                else None
            ),
            operations=[PreprocessingOperation.from_dict(o) for o in data.get("operations", [])],
            output_schema=(
                ModelInputSchema.from_dict(data["output_schema"])
                if data.get("output_schema")
                else None
            ),
            implementation_type=data.get("implementation_type", "python"),
            source_reference=data.get("source_reference"),
            checksum=data.get("checksum"),
            validation_status=data.get("validation_status", "NOT_VERIFIED"),
            created_at=datetime.fromisoformat(data["created_at"]),
        )


@dataclass
class PostprocessingContract:
    """Ordered postprocessing pipeline bound to a model output."""

    contract_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    version: int = 1
    output_schema: ModelOutputSchema | None = None
    operations: list[PostprocessingOperation] = field(default_factory=list)
    final_schema: ModelOutputSchema | None = None
    implementation_type: str = "python"
    source_reference: str | None = None
    checksum: str | None = None
    validation_status: str = "NOT_VERIFIED"
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.contract_id, str) or not self.contract_id.strip():
            raise ValueError("PostprocessingContract requires a non-empty contract_id")

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_id": self.contract_id,
            "version": self.version,
            "output_schema": self.output_schema.to_dict() if self.output_schema else None,
            "operations": [op.to_dict() for op in self.operations],
            "final_schema": self.final_schema.to_dict() if self.final_schema else None,
            "implementation_type": self.implementation_type,
            "source_reference": self.source_reference,
            "checksum": self.checksum,
            "validation_status": self.validation_status,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PostprocessingContract:
        return cls(
            contract_id=data["contract_id"],
            version=int(data.get("version", 1)),
            output_schema=(
                ModelOutputSchema.from_dict(data["output_schema"])
                if data.get("output_schema")
                else None
            ),
            operations=[PostprocessingOperation.from_dict(o) for o in data.get("operations", [])],
            final_schema=(
                ModelOutputSchema.from_dict(data["final_schema"])
                if data.get("final_schema")
                else None
            ),
            implementation_type=data.get("implementation_type", "python"),
            source_reference=data.get("source_reference"),
            checksum=data.get("checksum"),
            validation_status=data.get("validation_status", "NOT_VERIFIED"),
            created_at=datetime.fromisoformat(data["created_at"]),
        )
