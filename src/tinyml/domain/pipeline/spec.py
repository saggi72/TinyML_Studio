"""VS1-A pipeline specification: windowing, features, model, targets.

The spec is YAML, schema-versioned and hashed. The same spec + dataset version + seed must
produce the same artifact hash.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import TinyMLException

PIPELINE_SPEC_SCHEMA_VERSION = 1


class PipelineError(TinyMLException):
    """VS1-A pipeline failure."""

    default_code = "PIPELINE_ERROR"


class LabelPolicy(StrEnum):
    """How a window label is derived from per-sample labels."""

    MAJORITY = "majority"
    LAST = "last"
    ANY_FAULT = "any_fault"


class ModelKind(StrEnum):
    """Classical model families supported by VS1-A."""

    DECISION_TREE = "decision_tree"
    RANDOM_FOREST = "random_forest"
    LOGISTIC_REGRESSION = "logistic_regression"
    MLP = "mlp"


#: Feature names produced by the DSP library, per channel.
FEATURE_NAMES: tuple[str, ...] = (
    "mean",
    "std",
    "rms",
    "min",
    "max",
    "peak_to_peak",
    "skewness",
    "kurtosis",
    "crest_factor",
    "zero_crossing_rate",
)

#: Number of FFT band energies appended per channel.
FFT_BAND_COUNT = 4


@dataclass(frozen=True)
class WindowSpec:
    """Windowing parameters."""

    window_length: int
    hop_length: int
    sample_rate_hz: float
    channels: tuple[str, ...]
    label_policy: LabelPolicy = LabelPolicy.MAJORITY

    def __post_init__(self) -> None:
        if self.window_length < 2:
            raise PipelineError(
                "window_length must be >= 2",
                code="PIPELINE_SPEC_INVALID",
                context={"field": "window_length"},
            )
        if self.hop_length < 1:
            raise PipelineError(
                "hop_length must be >= 1",
                code="PIPELINE_SPEC_INVALID",
                context={"field": "hop_length"},
            )
        if self.sample_rate_hz <= 0:
            raise PipelineError(
                "sample_rate_hz must be positive",
                code="PIPELINE_SPEC_INVALID",
                context={"field": "sample_rate_hz"},
            )
        if not self.channels:
            raise PipelineError(
                "at least one channel is required",
                code="PIPELINE_SPEC_INVALID",
                context={"field": "channels"},
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "window_length": self.window_length,
            "hop_length": self.hop_length,
            "sample_rate_hz": self.sample_rate_hz,
            "channels": list(self.channels),
            "label_policy": self.label_policy.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WindowSpec:
        return cls(
            window_length=int(data["window_length"]),
            hop_length=int(data["hop_length"]),
            sample_rate_hz=float(data["sample_rate_hz"]),
            channels=tuple(data["channels"]),
            label_policy=LabelPolicy(data.get("label_policy", LabelPolicy.MAJORITY.value)),
        )


@dataclass(frozen=True)
class FeatureSpec:
    """Feature extraction parameters."""

    features: tuple[str, ...] = FEATURE_NAMES
    fft_length: int = 256
    fft_band_edges_hz: tuple[float, ...] = (0.0, 100.0, 300.0, 700.0, 1500.0)

    def __post_init__(self) -> None:
        unknown = set(self.features) - set(FEATURE_NAMES)
        if unknown:
            raise PipelineError(
                f"Unknown features: {', '.join(sorted(unknown))}",
                code="PIPELINE_SPEC_INVALID",
                context={"unknown": sorted(unknown)},
            )
        if self.fft_length < 4 or (self.fft_length & (self.fft_length - 1)) != 0:
            raise PipelineError(
                "fft_length must be a power of two >= 4",
                code="PIPELINE_SPEC_INVALID",
                context={"field": "fft_length"},
            )
        if len(self.fft_band_edges_hz) != FFT_BAND_COUNT + 1:
            raise PipelineError(
                f"fft_band_edges_hz must have {FFT_BAND_COUNT + 1} entries",
                code="PIPELINE_SPEC_INVALID",
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "features": list(self.features),
            "fft_length": self.fft_length,
            "fft_band_edges_hz": list(self.fft_band_edges_hz),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FeatureSpec:
        return cls(
            features=tuple(data.get("features", FEATURE_NAMES)),
            fft_length=int(data.get("fft_length", 256)),
            fft_band_edges_hz=tuple(
                data.get("fft_band_edges_hz", (0.0, 100.0, 300.0, 700.0, 1500.0))
            ),
        )


@dataclass(frozen=True)
class ModelSpec:
    """Model family and hyperparameters."""

    kind: ModelKind
    hyperparameters: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind.value, "hyperparameters": self.hyperparameters}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelSpec:
        return cls(
            kind=ModelKind(data["kind"]),
            hyperparameters=data.get("hyperparameters", {}),
        )


@dataclass(frozen=True)
class PipelineSpec:
    """Complete VS1-A pipeline specification."""

    dataset_version_id: str
    window: WindowSpec
    features: FeatureSpec
    model: ModelSpec
    target_profile_ids: tuple[str, ...] = ()
    seed: int = 42
    schema_version: int = PIPELINE_SPEC_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not isinstance(self.dataset_version_id, str) or not self.dataset_version_id.strip():
            raise PipelineError(
                "dataset_version_id must be a non-empty string",
                code="PIPELINE_SPEC_INVALID",
            )
        if self.schema_version != PIPELINE_SPEC_SCHEMA_VERSION:
            raise PipelineError(
                f"Unsupported pipeline spec schema version: {self.schema_version}",
                code="PIPELINE_SPEC_SCHEMA_UNSUPPORTED",
                context={"supported": PIPELINE_SPEC_SCHEMA_VERSION},
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "dataset_version_id": self.dataset_version_id,
            "window": self.window.to_dict(),
            "features": self.features.to_dict(),
            "model": self.model.to_dict(),
            "target_profile_ids": list(self.target_profile_ids),
            "seed": self.seed,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PipelineSpec:
        return cls(
            schema_version=int(data.get("schema_version", PIPELINE_SPEC_SCHEMA_VERSION)),
            dataset_version_id=data["dataset_version_id"],
            window=WindowSpec.from_dict(data["window"]),
            features=FeatureSpec.from_dict(data.get("features", {})),
            model=ModelSpec.from_dict(data["model"]),
            target_profile_ids=tuple(data.get("target_profile_ids", [])),
            seed=int(data.get("seed", 42)),
        )

    def spec_hash(self) -> str:
        """Deterministic hash of the spec content."""
        payload = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @classmethod
    def from_yaml(cls, text: str) -> PipelineSpec:
        import yaml

        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise PipelineError(
                "Invalid pipeline spec YAML",
                code="PIPELINE_SPEC_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc
        if not isinstance(data, dict):
            raise PipelineError(
                "Pipeline spec root must be a mapping",
                code="PIPELINE_SPEC_INVALID",
            )
        return cls.from_dict(data)

    def to_yaml(self) -> str:
        import yaml

        return yaml.safe_dump(self.to_dict(), sort_keys=False, allow_unicode=True)
