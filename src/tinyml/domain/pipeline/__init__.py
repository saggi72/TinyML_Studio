"""VS1-A pipeline domain: spec, windowing, DSP features."""

from tinyml.domain.pipeline.dsp import (
    extract_channel_features,
    extract_window_features,
    feature_names_for,
    fft_band_energies,
    hann_window,
)
from tinyml.domain.pipeline.spec import (
    FEATURE_NAMES,
    FFT_BAND_COUNT,
    PIPELINE_SPEC_SCHEMA_VERSION,
    FeatureSpec,
    LabelPolicy,
    ModelKind,
    ModelSpec,
    PipelineError,
    PipelineSpec,
    WindowSpec,
)
from tinyml.domain.pipeline.windowing import (
    Window,
    assert_no_group_leakage,
    group_split,
    make_windows,
)

__all__ = [
    "FEATURE_NAMES",
    "FFT_BAND_COUNT",
    "PIPELINE_SPEC_SCHEMA_VERSION",
    "FeatureSpec",
    "LabelPolicy",
    "ModelKind",
    "ModelSpec",
    "PipelineError",
    "PipelineSpec",
    "Window",
    "WindowSpec",
    "assert_no_group_leakage",
    "extract_channel_features",
    "extract_window_features",
    "feature_names_for",
    "fft_band_energies",
    "group_split",
    "hann_window",
    "make_windows",
]
