"""Unit tests for the VS1-A pipeline spec, windowing and DSP (VS1-A)."""

from __future__ import annotations

import numpy as np
import pytest

from tinyml.domain.pipeline import (
    FEATURE_NAMES,
    FeatureSpec,
    LabelPolicy,
    ModelKind,
    ModelSpec,
    PipelineError,
    PipelineSpec,
    WindowSpec,
    assert_no_group_leakage,
    extract_channel_features,
    feature_names_for,
    group_split,
    make_windows,
)


def _window_spec(**overrides) -> WindowSpec:  # noqa: ANN003
    data = {
        "window_length": 8,
        "hop_length": 4,
        "sample_rate_hz": 1000.0,
        "channels": ("a", "b"),
    }
    data.update(overrides)
    return WindowSpec(**data)


def _rows(n: int = 20, sessions: int = 2) -> list[dict]:
    rows = []
    for session in range(sessions):
        for i in range(n):
            rows.append(
                {
                    "a": float(i),
                    "b": float(i) * 2.0,
                    "label": "normal" if i % 3 else "fault",
                    "session": str(session),
                }
            )
    return rows


# -- spec ---------------------------------------------------------------------


def test_spec_roundtrip() -> None:
    spec = PipelineSpec(
        dataset_version_id="d1",
        window=_window_spec(),
        features=FeatureSpec(),
        model=ModelSpec(kind=ModelKind.DECISION_TREE),
    )

    restored = PipelineSpec.from_dict(spec.to_dict())

    assert restored.spec_hash() == spec.spec_hash()


def test_spec_hash_is_deterministic() -> None:
    spec = PipelineSpec(
        dataset_version_id="d1",
        window=_window_spec(),
        features=FeatureSpec(),
        model=ModelSpec(kind=ModelKind.DECISION_TREE),
    )

    assert spec.spec_hash() == spec.spec_hash()


def test_spec_hash_changes_with_content() -> None:
    first = PipelineSpec(
        dataset_version_id="d1",
        window=_window_spec(),
        features=FeatureSpec(),
        model=ModelSpec(kind=ModelKind.DECISION_TREE),
    )
    second = PipelineSpec(
        dataset_version_id="d2",
        window=_window_spec(),
        features=FeatureSpec(),
        model=ModelSpec(kind=ModelKind.DECISION_TREE),
    )

    assert first.spec_hash() != second.spec_hash()


def test_spec_rejects_empty_dataset() -> None:
    with pytest.raises(PipelineError, match="dataset_version_id"):
        PipelineSpec(
            dataset_version_id="",
            window=_window_spec(),
            features=FeatureSpec(),
            model=ModelSpec(kind=ModelKind.DECISION_TREE),
        )


def test_spec_rejects_unsupported_schema_version() -> None:
    with pytest.raises(PipelineError, match="Unsupported pipeline spec schema"):
        PipelineSpec(
            dataset_version_id="d1",
            window=_window_spec(),
            features=FeatureSpec(),
            model=ModelSpec(kind=ModelKind.DECISION_TREE),
            schema_version=99,
        )


def test_window_spec_rejects_short_window() -> None:
    with pytest.raises(PipelineError, match="window_length"):
        _window_spec(window_length=1)


def test_window_spec_rejects_zero_hop() -> None:
    with pytest.raises(PipelineError, match="hop_length"):
        _window_spec(hop_length=0)


def test_feature_spec_rejects_unknown_feature() -> None:
    with pytest.raises(PipelineError, match="Unknown features"):
        FeatureSpec(features=("bogus",))


def test_feature_spec_rejects_non_power_of_two_fft() -> None:
    with pytest.raises(PipelineError, match="power of two"):
        FeatureSpec(fft_length=100)


def test_spec_yaml_roundtrip() -> None:
    spec = PipelineSpec(
        dataset_version_id="d1",
        window=_window_spec(),
        features=FeatureSpec(),
        model=ModelSpec(kind=ModelKind.RANDOM_FOREST, hyperparameters={"n_estimators": 5}),
    )

    restored = PipelineSpec.from_yaml(spec.to_yaml())

    assert restored.spec_hash() == spec.spec_hash()


# -- windowing ----------------------------------------------------------------


def test_window_count_and_hop() -> None:
    rows = _rows(n=20, sessions=1)
    windows = make_windows(rows, _window_spec(window_length=8, hop_length=4))

    # (20 - 8) / 4 + 1 = 4 windows
    assert len(windows) == 4
    assert windows[0].start_index == 0
    assert windows[1].start_index == 4


def test_windows_never_span_sessions() -> None:
    rows = _rows(n=10, sessions=2)
    windows = make_windows(rows, _window_spec(window_length=8, hop_length=4))

    for window in windows:
        assert window.group in ("0", "1")
    # Each session yields (10-8)/4+1 = 1 window.
    assert len(windows) == 2


def test_label_policy_majority() -> None:
    rows = [
        {"a": 1.0, "b": 1.0, "label": "fault", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "fault", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "fault", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "normal", "session": "0"},
    ]
    windows = make_windows(
        rows, _window_spec(window_length=4, hop_length=4, label_policy=LabelPolicy.MAJORITY)
    )

    assert windows[0].label == "fault"


def test_label_policy_last() -> None:
    rows = [
        {"a": 1.0, "b": 1.0, "label": "fault", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "normal", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "normal", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "normal", "session": "0"},
    ]
    windows = make_windows(
        rows, _window_spec(window_length=4, hop_length=4, label_policy=LabelPolicy.LAST)
    )

    assert windows[0].label == "normal"


def test_label_policy_any_fault() -> None:
    rows = [
        {"a": 1.0, "b": 1.0, "label": "normal", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "normal", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "fault", "session": "0"},
        {"a": 1.0, "b": 1.0, "label": "normal", "session": "0"},
    ]
    windows = make_windows(
        rows, _window_spec(window_length=4, hop_length=4, label_policy=LabelPolicy.ANY_FAULT)
    )

    assert windows[0].label == "fault"


# -- group split --------------------------------------------------------------


def test_group_split_no_leakage() -> None:
    rows = _rows(n=40, sessions=6)
    windows = make_windows(rows, _window_spec(window_length=8, hop_length=8))

    train, test = group_split(windows, test_fraction=0.34, seed=42)

    assert_no_group_leakage(train, test)
    assert train and test


def test_group_split_leakage_detector_catches_overlap() -> None:
    rows = _rows(n=40, sessions=4)
    windows = make_windows(rows, _window_spec(window_length=8, hop_length=8))
    train, test = group_split(windows, seed=42)

    # Force a leak: take a train window and put it in the test set.
    leaked = [train[0]]
    with pytest.raises(Exception, match="Group leakage"):
        assert_no_group_leakage(train, leaked)


def test_group_split_requires_two_groups() -> None:
    rows = _rows(n=20, sessions=1)
    windows = make_windows(rows, _window_spec(window_length=8, hop_length=8))

    with pytest.raises(PipelineError, match="at least two groups"):
        group_split(windows)


def test_group_split_is_deterministic() -> None:
    rows = _rows(n=40, sessions=6)
    windows = make_windows(rows, _window_spec(window_length=8, hop_length=8))

    first = group_split(windows, seed=7)
    second = group_split(windows, seed=7)

    assert [w.group for w in first[0]] == [w.group for w in second[0]]


# -- DSP ----------------------------------------------------------------------


def test_feature_count() -> None:
    signal = np.sin(2 * np.pi * 50 * np.arange(256) / 1000.0)
    features = extract_channel_features(signal, 1000.0, FeatureSpec())

    assert len(features) == len(FEATURE_NAMES) + 4


def test_constant_signal_no_division_by_zero() -> None:
    signal = np.ones(256)
    features = extract_channel_features(signal, 1000.0, FeatureSpec())

    assert all(np.isfinite(features))
    # std == 0 → skewness and kurtosis are 0.0 by definition.
    assert features[FEATURE_NAMES.index("skewness")] == 0.0
    assert features[FEATURE_NAMES.index("kurtosis")] == 0.0


def test_all_zeros_signal() -> None:
    signal = np.zeros(256)
    features = extract_channel_features(signal, 1000.0, FeatureSpec())

    assert all(np.isfinite(features))
    assert features[FEATURE_NAMES.index("crest_factor")] == 0.0


def test_fft_band_energy_peaks_at_signal_frequency() -> None:
    # 50 Hz signal with bands 0-100, 100-300, 300-700, 700-1500 → energy in band 0.
    signal = np.sin(2 * np.pi * 50 * np.arange(256) / 1000.0)
    features = extract_channel_features(signal, 1000.0, FeatureSpec())
    bands = features[len(FEATURE_NAMES) :]

    assert bands[0] > bands[1]
    assert bands[0] > bands[2]


def test_feature_names_for_channels() -> None:
    names = feature_names_for(("a", "b"), FeatureSpec())

    assert len(names) == 2 * (len(FEATURE_NAMES) + 4)
    assert names[0] == "a_mean"
    assert "a_fft_band_0" in names
    assert "b_mean" in names
