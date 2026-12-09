"""Windowing and group-based splitting."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tinyml.core.exceptions import TinyMLException
from tinyml.domain.pipeline.spec import LabelPolicy, PipelineError, WindowSpec


@dataclass(frozen=True)
class Window:
    """One window of multi-channel samples with its label and group."""

    samples: tuple[tuple[float, ...], ...]  # (n_samples, n_channels)
    label: str
    group: str
    start_index: int

    @property
    def n_samples(self) -> int:
        return len(self.samples)

    @property
    def n_channels(self) -> int:
        return len(self.samples[0]) if self.samples else 0


def _resolve_label(labels: list[str], policy: LabelPolicy) -> str:
    if policy == LabelPolicy.LAST:
        return labels[-1]
    if policy == LabelPolicy.ANY_FAULT:
        faults = [label for label in labels if label != "normal"]
        return faults[0] if faults else "normal"
    # majority
    counts: dict[str, int] = {}
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
    return max(counts.items(), key=lambda item: (item[1], item[0]))[0]


def make_windows(
    rows: list[dict[str, Any]],
    spec: WindowSpec,
    *,
    label_column: str = "label",
    group_column: str = "session",
) -> list[Window]:
    """Cut rows into windows. Rows must be ordered by time within each group."""
    if not rows:
        return []

    windows: list[Window] = []
    # Group rows by session so windows never span sessions.
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(str(row[group_column]), []).append(row)

    for group_name, group_rows in groups.items():
        start = 0
        while start + spec.window_length <= len(group_rows):
            chunk = group_rows[start : start + spec.window_length]
            samples = tuple(
                tuple(float(row[channel]) for channel in spec.channels) for row in chunk
            )
            labels = [str(row[label_column]) for row in chunk]
            windows.append(
                Window(
                    samples=samples,
                    label=_resolve_label(labels, spec.label_policy),
                    group=group_name,
                    start_index=start,
                )
            )
            start += spec.hop_length
    return windows


def group_split(
    windows: list[Window],
    *,
    test_fraction: float = 0.3,
    seed: int = 42,
) -> tuple[list[Window], list[Window]]:
    """Split windows by group so no group appears in both train and test.

    This is the leakage guard: overlapping windows from one session must never be split
    across train and test.
    """
    if not 0.0 < test_fraction < 1.0:
        raise PipelineError(
            "test_fraction must be between 0 and 1",
            code="PIPELINE_SPLIT_INVALID",
        )
    groups = sorted({w.group for w in windows})
    if len(groups) < 2:
        raise PipelineError(
            "group split requires at least two groups",
            code="PIPELINE_SPLIT_INVALID",
            context={"groups": groups},
        )

    import random

    rng = random.Random(seed)
    shuffled = list(groups)
    rng.shuffle(shuffled)
    n_test = max(1, int(round(len(shuffled) * test_fraction)))
    n_test = min(n_test, len(shuffled) - 1)
    test_groups = set(shuffled[:n_test])

    train = [w for w in windows if w.group not in test_groups]
    test = [w for w in windows if w.group in test_groups]
    return train, test


def assert_no_group_leakage(train: list[Window], test: list[Window]) -> None:
    """Raise when any group appears in both splits."""
    overlap = {w.group for w in train} & {w.group for w in test}
    if overlap:
        raise TinyMLException(
            f"Group leakage detected: {', '.join(sorted(overlap))}",
            code="PIPELINE_LEAKAGE",
            context={"groups": sorted(overlap)},
        )
