"""Synthetic reference dataset generator (VS1-A).

Deterministic from a seed. Writes CSV files that are imported through the real CSV reader,
so the whole path is exercised. Every report produced from this data is labelled SYNTHETIC.

Classes:
    normal       base frequency + noise
    imbalance    amplified 1x harmonic
    looseness    multiple harmonics
    bearing      high-frequency bursts
"""

from __future__ import annotations

import csv
import math
import random
from dataclasses import dataclass
from pathlib import Path

DATASET_LABEL = "SYNTHETIC"

CLASSES: tuple[str, ...] = ("normal", "imbalance", "looseness", "bearing")

#: Samples per session and sample rate.
SAMPLES_PER_SESSION = 2048
SAMPLE_RATE_HZ = 1000.0
BASE_FREQUENCY_HZ = 50.0


@dataclass(frozen=True)
class SyntheticDataset:
    """Paths and metadata of a generated synthetic dataset."""

    directory: Path
    files: tuple[Path, ...]
    classes: tuple[str, ...]
    sessions_per_class: int
    sample_rate_hz: float
    label: str = DATASET_LABEL


def _signal_for_class(
    class_name: str, n: int, rng: random.Random, sample_rate: float
) -> tuple[list[float], list[float]]:
    """Return (channel_a, channel_b) for one session."""
    base = BASE_FREQUENCY_HZ
    channel_a: list[float] = []
    channel_b: list[float] = []
    for i in range(n):
        t = i / sample_rate
        phase = 2.0 * math.pi * base * t
        noise_a = rng.gauss(0.0, 0.05)
        noise_b = rng.gauss(0.0, 0.05)

        if class_name == "normal":
            a = math.sin(phase) + noise_a
            b = 0.8 * math.sin(phase + 0.3) + noise_b
        elif class_name == "imbalance":
            a = math.sin(phase) + 0.9 * math.sin(2.0 * phase) + noise_a
            b = 0.8 * math.sin(phase + 0.3) + 0.7 * math.sin(2.0 * phase) + noise_b
        elif class_name == "looseness":
            a = (
                math.sin(phase)
                + 0.6 * math.sin(2.0 * phase)
                + 0.5 * math.sin(3.0 * phase)
                + 0.4 * math.sin(4.0 * phase)
                + noise_a
            )
            b = (
                0.8 * math.sin(phase + 0.3)
                + 0.5 * math.sin(3.0 * phase)
                + 0.3 * math.sin(5.0 * phase)
                + noise_b
            )
        else:  # bearing
            burst = 0.0
            if (i % 97) < 6:
                burst = 1.2 * math.sin(2.0 * math.pi * 300.0 * t)
            a = math.sin(phase) + burst + noise_a
            b = 0.8 * math.sin(phase + 0.3) + 0.7 * burst + noise_b

        channel_a.append(a)
        channel_b.append(b)
    return channel_a, channel_b


def generate_synthetic_dataset(
    directory: Path,
    *,
    seed: int = 42,
    sessions_per_class: int = 4,
    samples_per_session: int = SAMPLES_PER_SESSION,
    sample_rate_hz: float = SAMPLE_RATE_HZ,
) -> SyntheticDataset:
    """Generate one CSV per session, deterministic from ``seed``."""
    directory.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    files: list[Path] = []

    for class_name in CLASSES:
        for session in range(sessions_per_class):
            channel_a, channel_b = _signal_for_class(
                class_name, samples_per_session, rng, sample_rate_hz
            )
            path = directory / f"{class_name}_session{session:02d}.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["timestamp", "channel_a", "channel_b", "label", "session"])
                for i, (a, b) in enumerate(zip(channel_a, channel_b, strict=True)):
                    writer.writerow(
                        [f"{i / sample_rate_hz:.6f}", f"{a:.6f}", f"{b:.6f}", class_name, session]
                    )
            files.append(path)

    return SyntheticDataset(
        directory=directory,
        files=tuple(files),
        classes=CLASSES,
        sessions_per_class=sessions_per_class,
        sample_rate_hz=sample_rate_hz,
    )
