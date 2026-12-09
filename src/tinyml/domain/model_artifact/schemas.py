"""Model input/output schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class DType(StrEnum):
    """Tensor data type."""

    FLOAT32 = "FLOAT32"
    FLOAT16 = "FLOAT16"
    INT8 = "INT8"
    UINT8 = "UINT8"
    INT16 = "INT16"
    INT32 = "INT32"
    INT64 = "INT64"
    BOOL = "BOOL"
    STRING = "STRING"
    CUSTOM = "CUSTOM"


class SemanticType(StrEnum):
    """Meaning of an input or output tensor."""

    CLASS_PROBABILITIES = "CLASS_PROBABILITIES"
    CLASS_LABEL = "CLASS_LABEL"
    REGRESSION_VALUE = "REGRESSION_VALUE"
    ANOMALY_SCORE = "ANOMALY_SCORE"
    BOUNDING_BOX = "BOUNDING_BOX"
    SEGMENTATION_MASK = "SEGMENTATION_MASK"
    TIME_SERIES_FORECAST = "TIME_SERIES_FORECAST"
    FEATURE_VECTOR = "FEATURE_VECTOR"
    RAW_SIGNAL = "RAW_SIGNAL"
    IMAGE = "IMAGE"
    CUSTOM = "CUSTOM"


def _validate_shape(shape: tuple[int, ...]) -> None:
    """Shape entries must be positive or -1 (dynamic)."""
    for dim in shape:
        if not isinstance(dim, int):
            raise ValueError(f"Shape dimension must be an int, got {type(dim).__name__}")
        if dim == 0 or dim < -1:
            raise ValueError(f"Shape dimension must be positive or -1, got {dim}")


@dataclass(frozen=True)
class ModelInputSchema:
    """Description of one model input.

    The batch dimension is never assumed: a shape without a leading batch dim is valid.
    """

    input_name: str
    shape: tuple[int, ...]
    dtype: DType
    layout: str | None = None
    semantic_type: SemanticType = SemanticType.CUSTOM
    unit: str | None = None
    optional: bool = False
    dynamic_dimensions: tuple[int, ...] = ()
    normalization: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.input_name, str) or not self.input_name.strip():
            raise ValueError("ModelInputSchema requires a non-empty input_name")
        _validate_shape(self.shape)
        for dim in self.dynamic_dimensions:
            if dim < 0 or dim >= len(self.shape):
                raise ValueError(
                    f"dynamic dimension index {dim} out of range for shape {self.shape}"
                )

    @property
    def has_dynamic_dimensions(self) -> bool:
        return bool(self.dynamic_dimensions) or any(d == -1 for d in self.shape)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_name": self.input_name,
            "shape": list(self.shape),
            "dtype": self.dtype.value,
            "layout": self.layout,
            "semantic_type": self.semantic_type.value,
            "unit": self.unit,
            "optional": self.optional,
            "dynamic_dimensions": list(self.dynamic_dimensions),
            "normalization": self.normalization,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelInputSchema:
        return cls(
            input_name=data["input_name"],
            shape=tuple(data["shape"]),
            dtype=DType(data["dtype"]),
            layout=data.get("layout"),
            semantic_type=SemanticType(data.get("semantic_type", SemanticType.CUSTOM.value)),
            unit=data.get("unit"),
            optional=bool(data.get("optional", False)),
            dynamic_dimensions=tuple(data.get("dynamic_dimensions", [])),
            normalization=data.get("normalization", {}),
            metadata=data.get("metadata", {}),
        )


@dataclass(frozen=True)
class ModelOutputSchema:
    """Description of one model output."""

    output_name: str
    shape: tuple[int, ...]
    dtype: DType
    semantic_type: SemanticType = SemanticType.CUSTOM
    layout: str | None = None
    postprocessing: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.output_name, str) or not self.output_name.strip():
            raise ValueError("ModelOutputSchema requires a non-empty output_name")
        _validate_shape(self.shape)

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_name": self.output_name,
            "shape": list(self.shape),
            "dtype": self.dtype.value,
            "semantic_type": self.semantic_type.value,
            "layout": self.layout,
            "postprocessing": self.postprocessing,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelOutputSchema:
        return cls(
            output_name=data["output_name"],
            shape=tuple(data["shape"]),
            dtype=DType(data["dtype"]),
            semantic_type=SemanticType(data.get("semantic_type", SemanticType.CUSTOM.value)),
            layout=data.get("layout"),
            postprocessing=data.get("postprocessing", {}),
            metadata=data.get("metadata", {}),
        )
