"""Model format declarations.

Declaring a format here does **not** mean the system can read, inspect or convert it.
Each format carries its own support status.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class SupportStatus(StrEnum):
    """How well a format is supported by this build."""

    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    NOT_VERIFIED = "NOT_VERIFIED"


class ModelType(StrEnum):
    """Kind of model task."""

    CLASSIFICATION = "CLASSIFICATION"
    REGRESSION = "REGRESSION"
    TIME_SERIES = "TIME_SERIES"
    COMPUTER_VISION = "COMPUTER_VISION"
    ANOMALY_DETECTION = "ANOMALY_DETECTION"
    CLUSTERING = "CLUSTERING"
    CUSTOM = "CUSTOM"


@dataclass(frozen=True)
class ModelFormat:
    """Declared model format with independent capability flags."""

    format_id: str
    name: str
    extension: str
    media_type: str = "application/octet-stream"
    version: str = "1.0"
    support_status: SupportStatus = SupportStatus.NOT_IMPLEMENTED
    inspection_capability: bool = False
    conversion_capability: bool = False
    deployment_capability: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.format_id, str) or not self.format_id.strip():
            raise ValueError("ModelFormat requires a non-empty format_id")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("ModelFormat requires a non-empty name")

    def to_dict(self) -> dict[str, Any]:
        return {
            "format_id": self.format_id,
            "name": self.name,
            "extension": self.extension,
            "media_type": self.media_type,
            "version": self.version,
            "support_status": self.support_status.value,
            "inspection_capability": self.inspection_capability,
            "conversion_capability": self.conversion_capability,
            "deployment_capability": self.deployment_capability,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelFormat:
        return cls(
            format_id=data["format_id"],
            name=data["name"],
            extension=data.get("extension", ""),
            media_type=data.get("media_type", "application/octet-stream"),
            version=data.get("version", "1.0"),
            support_status=SupportStatus(
                data.get("support_status", SupportStatus.NOT_IMPLEMENTED.value)
            ),
            inspection_capability=bool(data.get("inspection_capability", False)),
            conversion_capability=bool(data.get("conversion_capability", False)),
            deployment_capability=bool(data.get("deployment_capability", False)),
            metadata=data.get("metadata", {}),
        )


#: Built-in format declarations. Support status reflects this build honestly:
#: only the native manifest format has an inspector in ADP-M02.
BUILTIN_FORMATS: tuple[ModelFormat, ...] = (
    ModelFormat(
        format_id="CUSTOM_MANIFEST",
        name="TinyML Studio Native Manifest",
        extension=".json",
        media_type="application/json",
        support_status=SupportStatus.SUPPORTED,
        inspection_capability=True,
        conversion_capability=False,
        deployment_capability=False,
    ),
    ModelFormat(
        format_id="ONNX",
        name="ONNX",
        extension=".onnx",
        media_type="application/octet-stream",
        support_status=SupportStatus.DEPENDENCY_MISSING,
        inspection_capability=False,
        conversion_capability=False,
        deployment_capability=False,
        metadata={"requires": "onnx"},
    ),
    ModelFormat(
        format_id="TFLITE",
        name="TensorFlow Lite",
        extension=".tflite",
        support_status=SupportStatus.NOT_IMPLEMENTED,
        inspection_capability=False,
    ),
    ModelFormat(
        format_id="TFLITE_MICRO",
        name="TensorFlow Lite Micro artifact",
        extension=".tflm",
        support_status=SupportStatus.NOT_IMPLEMENTED,
    ),
    ModelFormat(
        format_id="TF_SAVEDMODEL",
        name="TensorFlow SavedModel",
        extension="",
        support_status=SupportStatus.NOT_IMPLEMENTED,
    ),
    ModelFormat(
        format_id="PYTORCH_EXPORT",
        name="PyTorch exported artifact",
        extension=".pt",
        support_status=SupportStatus.NOT_IMPLEMENTED,
    ),
    ModelFormat(
        format_id="NATIVE_C",
        name="Native C source",
        extension=".c",
        support_status=SupportStatus.NOT_IMPLEMENTED,
    ),
    ModelFormat(
        format_id="NATIVE_CPP",
        name="Native C++ source",
        extension=".cpp",
        support_status=SupportStatus.NOT_IMPLEMENTED,
    ),
    ModelFormat(
        format_id="CLASSICAL_NATIVE",
        name="Classical ML native representation",
        extension=".json",
        support_status=SupportStatus.NOT_IMPLEMENTED,
    ),
)


def get_builtin_format(format_id: str) -> ModelFormat | None:
    """Return a built-in format declaration by id."""
    return next((f for f in BUILTIN_FORMATS if f.format_id == format_id), None)
