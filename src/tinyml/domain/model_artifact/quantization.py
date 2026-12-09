"""Quantization metadata."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class QuantizationType(StrEnum):
    """Quantization scheme applied to a model."""

    NONE = "NONE"
    DYNAMIC = "DYNAMIC"
    FLOAT16 = "FLOAT16"
    INT8 = "INT8"
    UINT8 = "UINT8"
    INT16 = "INT16"
    CUSTOM = "CUSTOM"


@dataclass(frozen=True)
class TensorQuantization:
    """Per-tensor quantization parameters."""

    tensor_name: str
    scale: float
    zero_point: int
    dtype: str = "INT8"

    def __post_init__(self) -> None:
        if not isinstance(self.tensor_name, str) or not self.tensor_name.strip():
            raise ValueError("TensorQuantization requires a non-empty tensor_name")
        if self.scale <= 0:
            raise ValueError("Quantization scale must be positive")

    def to_dict(self) -> dict[str, Any]:
        return {
            "tensor_name": self.tensor_name,
            "scale": self.scale,
            "zero_point": self.zero_point,
            "dtype": self.dtype,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TensorQuantization:
        return cls(
            tensor_name=data["tensor_name"],
            scale=float(data["scale"]),
            zero_point=int(data["zero_point"]),
            dtype=data.get("dtype", "INT8"),
        )


@dataclass(frozen=True)
class QuantizationMetadata:
    """Quantization description. Parameters are never invented when absent."""

    quantization_type: QuantizationType = QuantizationType.NONE
    input_scale: float | None = None
    input_zero_point: int | None = None
    output_scale: float | None = None
    output_zero_point: int | None = None
    tensor_quantization: tuple[TensorQuantization, ...] = ()
    per_channel: bool = False
    quantized_dtype: str | None = None
    calibration_dataset_reference: str | None = None
    calibration_method: str | None = None
    quantization_version: str = "1"

    def __post_init__(self) -> None:
        for name in ("input_scale", "output_scale"):
            value = getattr(self, name)
            if value is not None and value <= 0:
                raise ValueError(f"QuantizationMetadata.{name} must be positive when set")

    @property
    def is_quantized(self) -> bool:
        return self.quantization_type != QuantizationType.NONE

    def to_dict(self) -> dict[str, Any]:
        return {
            "quantization_type": self.quantization_type.value,
            "input_scale": self.input_scale,
            "input_zero_point": self.input_zero_point,
            "output_scale": self.output_scale,
            "output_zero_point": self.output_zero_point,
            "tensor_quantization": [t.to_dict() for t in self.tensor_quantization],
            "per_channel": self.per_channel,
            "quantized_dtype": self.quantized_dtype,
            "calibration_dataset_reference": self.calibration_dataset_reference,
            "calibration_method": self.calibration_method,
            "quantization_version": self.quantization_version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> QuantizationMetadata:
        data = data or {}
        return cls(
            quantization_type=QuantizationType(
                data.get("quantization_type", QuantizationType.NONE.value)
            ),
            input_scale=data.get("input_scale"),
            input_zero_point=data.get("input_zero_point"),
            output_scale=data.get("output_scale"),
            output_zero_point=data.get("output_zero_point"),
            tensor_quantization=tuple(
                TensorQuantization.from_dict(t) for t in data.get("tensor_quantization", [])
            ),
            per_channel=bool(data.get("per_channel", False)),
            quantized_dtype=data.get("quantized_dtype"),
            calibration_dataset_reference=data.get("calibration_dataset_reference"),
            calibration_method=data.get("calibration_method"),
            quantization_version=data.get("quantization_version", "1"),
        )
