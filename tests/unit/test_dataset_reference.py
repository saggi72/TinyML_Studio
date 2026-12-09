"""Unit tests for DatasetReference serialization (M01)."""

from __future__ import annotations

import pytest

from tinyml.core.exceptions import DatasetError
from tinyml.domain.dataset import DatasetReference


def test_reference_roundtrip() -> None:
    ref = DatasetReference(
        dataset_id="d1",
        name="Demo",
        relative_path="datasets/d1",
        format="csv",
        metadata={"rows": 10},
    )

    restored = DatasetReference.from_dict(ref.to_dict())

    assert restored == ref


def test_reference_rejects_empty_fields() -> None:
    with pytest.raises(DatasetError, match="dataset_id"):
        DatasetReference("", "n", "p")
    with pytest.raises(DatasetError, match="name"):
        DatasetReference("d", "", "p")
    with pytest.raises(DatasetError, match="relative_path"):
        DatasetReference("d", "n", "")


def test_reference_from_dict_missing_field() -> None:
    with pytest.raises(DatasetError, match="missing required field"):
        DatasetReference.from_dict({"dataset_id": "d"})


def test_reference_from_dict_non_mapping() -> None:
    with pytest.raises(DatasetError, match="must be a mapping"):
        DatasetReference.from_dict([])  # type: ignore[arg-type]


def test_reference_defaults() -> None:
    ref = DatasetReference("d", "n", "p")

    assert ref.format == "unknown"
    assert ref.metadata == {}
