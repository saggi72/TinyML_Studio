"""Unit tests for the dataset domain model (M01)."""

from __future__ import annotations

import pytest

from tinyml.core.exceptions import DatasetError
from tinyml.domain.dataset import (
    ColumnDataType,
    ColumnRole,
    Dataset,
    DatasetColumn,
    DatasetFileReference,
    DatasetLifecycle,
    DatasetMetadata,
    DatasetSchema,
    DatasetStatistics,
    DatasetType,
    DatasetVersion,
    ValidationSummary,
)

# -- Dataset ------------------------------------------------------------------


def test_create_dataset_defaults() -> None:
    dataset = Dataset.create("project-1", "Sensor Data", dataset_type=DatasetType.TIME_SERIES)

    assert dataset.dataset_id
    assert dataset.project_id == "project-1"
    assert dataset.name == "Sensor Data"
    assert dataset.dataset_type == DatasetType.TIME_SERIES
    assert dataset.lifecycle == DatasetLifecycle.ACTIVE
    assert dataset.current_version is None
    assert dataset.created_at.tzinfo is not None


def test_dataset_rejects_empty_id() -> None:
    with pytest.raises(DatasetError, match="dataset_id"):
        Dataset(dataset_id="", project_id="p", name="n")


def test_dataset_rejects_empty_project_id() -> None:
    with pytest.raises(DatasetError, match="project_id"):
        Dataset(dataset_id="d", project_id="  ", name="n")


def test_dataset_rejects_empty_name() -> None:
    with pytest.raises(DatasetError, match="name"):
        Dataset(dataset_id="d", project_id="p", name="")


def test_dataset_rejects_invalid_type() -> None:
    with pytest.raises(DatasetError, match="Invalid dataset field value"):
        Dataset.from_dict(
            {
                "dataset_id": "d",
                "project_id": "p",
                "name": "n",
                "dataset_type": "bogus",
                "created_at": "2026-01-01T00:00:00+00:00",
                "updated_at": "2026-01-01T00:00:00+00:00",
            }
        )


def test_dataset_rejects_invalid_lifecycle() -> None:
    with pytest.raises(DatasetError, match="Invalid dataset field value"):
        Dataset.from_dict(
            {
                "dataset_id": "d",
                "project_id": "p",
                "name": "n",
                "lifecycle": "bogus",
                "created_at": "2026-01-01T00:00:00+00:00",
                "updated_at": "2026-01-01T00:00:00+00:00",
            }
        )


def test_dataset_rejects_negative_current_version() -> None:
    with pytest.raises(DatasetError, match="Current version"):
        Dataset(dataset_id="d", project_id="p", name="n", current_version=0)


def test_dataset_roundtrip() -> None:
    dataset = Dataset.create("p", "n", dataset_type=DatasetType.TABULAR)
    dataset.current_version = 2

    restored = Dataset.from_dict(dataset.to_dict())

    assert restored == dataset


def test_dataset_from_dict_missing_field() -> None:
    with pytest.raises(DatasetError, match="missing required field"):
        Dataset.from_dict({"dataset_id": "d"})


# -- Metadata -----------------------------------------------------------------


def test_metadata_defaults_are_unknown() -> None:
    metadata = DatasetMetadata()

    assert metadata.source_information is None
    assert metadata.sampling_rate_hz is None
    assert metadata.units is None


def test_metadata_rejects_non_positive_sampling_rate() -> None:
    with pytest.raises(DatasetError, match="Sampling rate"):
        DatasetMetadata(sampling_rate_hz=0)


def test_metadata_roundtrip() -> None:
    metadata = DatasetMetadata(
        source_information="bench rig",
        sampling_rate_hz=1000.0,
        units={"accel": "m/s^2"},
        notes="n",
    )

    assert DatasetMetadata.from_dict(metadata.to_dict()) == metadata


# -- Schema -------------------------------------------------------------------


def test_schema_rejects_duplicate_columns() -> None:
    with pytest.raises(DatasetError, match="Duplicate column names"):
        DatasetSchema(
            columns=[
                DatasetColumn("x", ColumnDataType.FLOAT),
                DatasetColumn("x", ColumnDataType.FLOAT),
            ]
        )


def test_column_rejects_empty_name() -> None:
    with pytest.raises(DatasetError, match="Column name"):
        DatasetColumn("")


def test_column_rejects_negative_missing_count() -> None:
    with pytest.raises(DatasetError, match="missing count"):
        DatasetColumn("x", missing_count=-1)


def test_schema_roundtrip() -> None:
    schema = DatasetSchema(
        columns=[
            DatasetColumn("time", ColumnDataType.DATETIME, role=ColumnRole.TIMESTAMP),
            DatasetColumn("value", ColumnDataType.FLOAT, role=ColumnRole.FEATURE, unit="V"),
        ]
    )

    restored = DatasetSchema.from_dict(schema.to_dict())

    assert restored.schema_id == schema.schema_id
    assert [c.name for c in restored.columns] == ["time", "value"]
    assert restored.column("value").unit == "V"


def test_column_rejects_invalid_role() -> None:
    with pytest.raises(DatasetError, match="Invalid dataset column value"):
        DatasetColumn.from_dict({"name": "x", "role": "bogus"})


# -- File reference -----------------------------------------------------------


def test_file_reference_rejects_absolute_path() -> None:
    with pytest.raises(DatasetError, match="relative"):
        DatasetFileReference("f", "/etc/passwd")


def test_file_reference_rejects_parent_traversal() -> None:
    with pytest.raises(DatasetError, match="relative"):
        DatasetFileReference("f", "../escape.csv")


def test_file_reference_rejects_windows_drive() -> None:
    with pytest.raises(DatasetError, match="relative"):
        DatasetFileReference("f", "C:/data.csv")


def test_file_reference_roundtrip() -> None:
    ref = DatasetFileReference("f1", "source/data.csv", format="csv", size_bytes=10, checksum="abc")

    assert DatasetFileReference.from_dict(ref.to_dict()) == ref


# -- Statistics ---------------------------------------------------------------


def test_statistics_rejects_negative_values() -> None:
    with pytest.raises(DatasetError, match="row_count"):
        DatasetStatistics(row_count=-1)


def test_statistics_roundtrip() -> None:
    stats = DatasetStatistics(row_count=10, column_count=3, missing_values=0)

    assert DatasetStatistics.from_dict(stats.to_dict()) == stats


# -- Validation summary -------------------------------------------------------


def test_validation_summary_rejects_negative_issue_count() -> None:
    with pytest.raises(DatasetError, match="issue count"):
        ValidationSummary(is_valid=False, issue_count=-1)


def test_validation_summary_roundtrip() -> None:
    summary = ValidationSummary(is_valid=False, issue_count=1, issues=["bad row"])

    assert ValidationSummary.from_dict(summary.to_dict()) == summary


# -- Version ------------------------------------------------------------------


def test_version_create_defaults() -> None:
    version = DatasetVersion.create("d", 1, "checksum")

    assert version.version_id
    assert version.version_number == 1
    assert version.parent_version_number is None
    assert version.created_at.tzinfo is not None


def test_version_rejects_zero_number() -> None:
    with pytest.raises(DatasetError, match="Version number"):
        DatasetVersion.create("d", 0, "c")


def test_version_rejects_parent_not_lower() -> None:
    with pytest.raises(DatasetError, match="Parent version"):
        DatasetVersion.create("d", 2, "c", parent_version_number=2)


def test_version_rejects_empty_checksum() -> None:
    with pytest.raises(DatasetError, match="checksum"):
        DatasetVersion.create("d", 1, "")


def test_version_is_immutable() -> None:
    version = DatasetVersion.create("d", 1, "c")

    with pytest.raises(AttributeError):
        version.version_number = 2  # type: ignore[misc]


def test_version_roundtrip() -> None:
    version = DatasetVersion.create(
        "d",
        2,
        "checksum",
        parent_version_number=1,
        schema_snapshot=DatasetSchema(columns=[DatasetColumn("x")]),
        file_references=(DatasetFileReference("f", "source/a.csv"),),
        statistics=DatasetStatistics(row_count=5),
        validation_summary=ValidationSummary(is_valid=True),
    )

    restored = DatasetVersion.from_dict(version.to_dict())

    assert restored == version
