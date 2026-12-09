"""DSP feature library — Python reference implementation (numpy only).

Formulas are defined once here and mirrored exactly in the generated C99 code:

- ``std``, ``skewness``, ``kurtosis`` use the **population** convention (divide by N).
- ``crest_factor`` = max(|x|) / rms; when rms == 0 the feature is 0.0.
- ``kurtosis`` is the raw (non-excess) kurtosis; when std == 0 it is 0.0.
- ``zero_crossing_rate`` counts sign changes between consecutive samples, divided by
  (N - 1).
- FFT band energy: Hann window, real FFT of length ``fft_length`` (zero-padded or
  truncated), energy summed over bins whose centre frequency falls in the band, then
  divided by the number of bins in the band.
"""

from __future__ import annotations

import math

import numpy as np

from tinyml.domain.pipeline.spec import FEATURE_NAMES, FFT_BAND_COUNT, FeatureSpec


def _safe_div(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator != 0.0 else 0.0


def hann_window(n: int) -> np.ndarray:
    """Periodic Hann window."""
    if n == 1:
        return np.ones(1, dtype=np.float64)
    k = np.arange(n, dtype=np.float64)
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * k / n)


def fft_band_energies(
    signal: np.ndarray,
    sample_rate_hz: float,
    spec: FeatureSpec,
) -> list[float]:
    """Return ``FFT_BAND_COUNT`` band energies for one channel."""
    n = spec.fft_length
    x = np.asarray(signal, dtype=np.float64)
    x = x[:n] if x.size >= n else np.concatenate([x, np.zeros(n - x.size, dtype=np.float64)])
    windowed = x * hann_window(n)
    spectrum = np.fft.rfft(windowed)
    power = (spectrum.real**2 + spectrum.imag**2) / n
    freqs = np.fft.rfftfreq(n, d=1.0 / sample_rate_hz)

    energies: list[float] = []
    edges = spec.fft_band_edges_hz
    for band in range(FFT_BAND_COUNT):
        low, high = edges[band], edges[band + 1]
        mask = (freqs >= low) & (freqs < high)
        count = int(mask.sum())
        energies.append(float(power[mask].sum() / count) if count else 0.0)
    return energies


def extract_channel_features(
    signal: np.ndarray,
    sample_rate_hz: float,
    spec: FeatureSpec,
) -> list[float]:
    """Extract all features for one channel, in ``FEATURE_NAMES`` order + FFT bands."""
    x = np.asarray(signal, dtype=np.float64)
    n = x.size
    mean = float(x.mean()) if n else 0.0
    centered = x - mean
    std = float(np.sqrt(np.mean(centered**2))) if n else 0.0
    rms = float(np.sqrt(np.mean(x**2))) if n else 0.0
    minimum = float(x.min()) if n else 0.0
    maximum = float(x.max()) if n else 0.0
    peak_to_peak = maximum - minimum
    abs_max = float(np.max(np.abs(x))) if n else 0.0

    if std != 0.0 and n:
        skewness = float(np.mean(centered**3) / std**3)
        kurtosis = float(np.mean(centered**4) / std**4)
    else:
        skewness = 0.0
        kurtosis = 0.0

    crest_factor = _safe_div(abs_max, rms)
    if n > 1:
        signs = np.signbit(x)
        zero_crossings = int(np.count_nonzero(signs[1:] != signs[:-1]))
        zero_crossing_rate = zero_crossings / (n - 1)
    else:
        zero_crossing_rate = 0.0

    values = {
        "mean": mean,
        "std": std,
        "rms": rms,
        "min": minimum,
        "max": maximum,
        "peak_to_peak": peak_to_peak,
        "skewness": skewness,
        "kurtosis": kurtosis,
        "crest_factor": crest_factor,
        "zero_crossing_rate": zero_crossing_rate,
    }
    features = [values[name] for name in FEATURE_NAMES if name in spec.features]
    features.extend(fft_band_energies(x, sample_rate_hz, spec))
    return features


def extract_window_features(
    samples: tuple[tuple[float, ...], ...],
    sample_rate_hz: float,
    spec: FeatureSpec,
) -> list[float]:
    """Extract features for all channels of one window (channel-major order)."""
    if not samples:
        return []
    n_channels = len(samples[0])
    features: list[float] = []
    for channel in range(n_channels):
        signal = np.array([row[channel] for row in samples], dtype=np.float64)
        features.extend(extract_channel_features(signal, sample_rate_hz, spec))
    return features


def feature_names_for(channels: tuple[str, ...], spec: FeatureSpec) -> list[str]:
    """Human-readable feature names in extraction order."""
    names: list[str] = []
    base = [name for name in FEATURE_NAMES if name in spec.features]
    for channel in channels:
        names.extend(f"{channel}_{name}" for name in base)
        names.extend(f"{channel}_fft_band_{i}" for i in range(FFT_BAND_COUNT))
    return names


def is_finite(value: float) -> bool:
    return math.isfinite(value)
