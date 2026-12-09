# PHASE 02 — DATA MODEL (M01)

**Date:** 2026-12-08
**Scope:** Dataset domain model
**Convention:** dataclasses (consistent with Phase 01 domain), `uuid4().hex` string IDs,
timezone-aware UTC timestamps, `DatasetError` for all validation failures.

---

## 1. Entity Overview

```
Dataset ──1:N──> DatasetVersion ──N:1──> DatasetSchema ──1:N──> DatasetColumn
   │                  │
   │                  ├──> DatasetMetadata (snapshot)
   │                  ├──> DatasetFileReference (N)
   │                  ├──> DatasetStatistics
   │                  └──> ValidationSummary
   │
   └──> DatasetMetadata (current)

DatasetReference ── lightweight pointer used by workflows (not an entity)
```

## 2. Dataset

| Field | Type | Required | Notes |
|---|---|---|---|
| `dataset_id` | str | ✔ | UUID hex |
| `project_id` | str | ✔ | Project-scoped ownership |
| `name` | str | ✔ | Non-empty |
| `dataset_type` | `DatasetType` | — | Default `UNKNOWN` |
| `lifecycle` | `DatasetLifecycle` | — | Default `ACTIVE` |
| `description` | str | — | |
| `metadata` | `DatasetMetadata` | — | Default empty |
| `current_version` | int \| None | — | Must be ≥ 1 when set |
| `created_at` / `updated_at` | datetime | — | UTC |

`DatasetType`: `TABULAR`, `TIME_SERIES`, `IMAGE`, `ENGINEERING`, `UNKNOWN`.
`DatasetLifecycle`: `ACTIVE`, `ARCHIVED`, `DELETED`, `INVALID`.

## 3. DatasetVersion (immutable, `frozen=True`)

| Field | Type | Required | Notes |
|---|---|---|---|
| `version_id` | str | ✔ | UUID hex |
| `dataset_id` | str | ✔ | |
| `version_number` | int | ✔ | ≥ 1, unique per dataset |
| `content_checksum` | str | ✔ | Non-empty |
| `metadata_snapshot` | `DatasetMetadata` | — | |
| `schema_snapshot` | `DatasetSchema \| None` | — | |
| `parent_version_number` | int \| None | — | Must be < `version_number` |
| `file_references` | tuple[`DatasetFileReference`] | — | |
| `statistics` | `DatasetStatistics \| None` | — | |
| `validation_summary` | `ValidationSummary \| None` | — | |
| `created_at` | datetime | — | UTC |

## 4. DatasetSchema / DatasetColumn

`DatasetColumn` (frozen): `name` (required), `data_type`, `nullable`, `unit`,
`description`, `role`, `missing_count` (≥ 0 when set).

`ColumnDataType`: `INTEGER`, `FLOAT`, `BOOLEAN`, `STRING`, `DATETIME`, `CATEGORY`,
`IMAGE_REFERENCE`, `UNKNOWN`.

`ColumnRole`: `FEATURE`, `TARGET`, `TIMESTAMP`, `ID`, `IGNORE`, `UNKNOWN`.

`DatasetSchema`: `schema_id`, `columns`, `created_at`. Duplicate column names are rejected.

## 5. DatasetFileReference (frozen)

`file_id`, `relative_path` (must be relative, no `..`, no drive letters), `format`,
`size_bytes` (≥ 0), `checksum`.

## 6. DatasetStatistics / ValidationSummary

`DatasetStatistics`: `row_count`, `column_count`, `missing_values` (all ≥ 0 or `None`),
`computed_at`. Unmeasured values stay `None` — never guessed.

`ValidationSummary`: `is_valid`, `issue_count` (≥ 0), `issues`, `validated_at`.

## 7. DatasetMetadata

`source_information`, `acquisition_conditions`, `sampling_rate_hz` (> 0 when set),
`units`, `notes`, `custom`.

**Rule:** unknown acquisition conditions, sampling rates, units and source information
remain `None`. The model never invents them.

## 8. DatasetReference (lightweight pointer)

`dataset_id`, `name`, `relative_path`, `format`, `metadata`. Now has `to_dict()` /
`from_dict()` with validation. It remains a pointer for workflows — it is **not** a
Dataset entity and does not duplicate dataset metadata.

## 9. Serialization

Every entity implements `to_dict()` / `from_dict()`. `from_dict` raises `DatasetError`
with code `DATASET_INVALID` for: non-mapping input, missing required fields, invalid enum
values, and invalid field values.

## 10. Test Coverage (M01)

36 tests in `tests/unit/test_dataset_domain.py` and `tests/unit/test_dataset_reference.py`:
creation defaults, empty/invalid IDs, invalid type/lifecycle, metadata validation,
schema duplicate columns, column validation, file reference path security, statistics
validation, version number/parent/checksum constraints, immutability, round-trips,
invalid payloads.
