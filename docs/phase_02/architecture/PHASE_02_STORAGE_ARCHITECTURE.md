# PHASE 02 — STORAGE ARCHITECTURE (M03)

**Date:** 2026-12-08
**Scope:** Dataset storage manager
**Separation:** `DatasetRepository` owns database metadata; `DatasetStorage` owns
filesystem artifacts. They never overlap.

---

## 1. Layout

Inside a project directory (`Project.project_path`, user-chosen):

```
<project>/
  datasets/
    <dataset_id>/
      dataset.json
      versions/
        v0001/
          metadata.json
          schema.json
          source/
          data/
        v0002/
          ...
      previews/
      cache/
```

Version directories are zero-padded (`v0001`, `v1234`) for deterministic sorting.

## 2. Class

`infrastructure/storage/dataset_storage.py` — `DatasetStorage(project_path)`.

| Method | Purpose |
|---|---|
| `root` | Resolved datasets root |
| `dataset_dir(id)` | Safe dataset directory path |
| `version_dir(id, n)` | Safe version directory path |
| `create_root()` | Create the datasets root |
| `create_dataset_dir(id, metadata=None)` | Create dataset dir + subdirs + `dataset.json` |
| `create_version_dir(id, n, metadata=None, schema=None)` | Create version dir + `source/`, `data/` |
| `store_artifact(id, n, source_file, area="source", overwrite=False)` | Copy a file in, return `StoredArtifact` |
| `list_artifacts(id, n)` | Deterministic artifact listing |
| `verify_artifact(id, n, relative_path, expected_checksum)` | Integrity check |
| `write_metadata` / `write_schema` | Atomic JSON writes |
| `read_json(path)` | Read JSON confined to the storage root |
| `archive_storage(id)` | Move dataset dir to `<project>/artifacts/datasets/<id>` |
| `delete_storage(id)` | Remove dataset dir |
| `cleanup_cache(id)` | Remove cache entries, return count |

Helpers: `compute_checksum(path)` (streamed SHA-256), `compute_checksum_bytes(data)`.

## 3. Security Rules

| Rule | Implementation |
|---|---|
| Path traversal | `_safe_path` rejects absolute components, `..`, and any resolved path outside the root (covers symlink escapes) |
| Accidental overwrite | `store_artifact` refuses existing targets unless `overwrite=True`; archive refuses existing targets |
| Confined reads | `read_json` rejects paths outside the root |
| Atomic writes | `atomic_write_json` / `atomic_write_text` (temp file + `os.replace`) |
| Permission errors | `OSError` wrapped as `DATASET_STORAGE_WRITE_ERROR` / `READ_ERROR` |
| Source preservation | Copy happens before any metadata write; a failed copy leaves the source untouched |
| Temp cleanup | `cleanup_cache` removes cache entries; atomic writes remove their temp files on failure |
| No execution | Stored files are only read/copied — never executed |
| No pickle | Only JSON is used for metadata |

## 4. Error Codes

`DATASET_STORAGE_INVALID_PATH`, `DATASET_STORAGE_PATH_TRAVERSAL`,
`DATASET_STORAGE_FILE_NOT_FOUND`, `DATASET_STORAGE_EXISTS`,
`DATASET_STORAGE_WRITE_ERROR`, `DATASET_STORAGE_READ_ERROR`,
`DATASET_STORAGE_NOT_FOUND`.

## 5. Test Coverage (M03)

`tests/integration/test_dataset_storage.py` — root/dataset/version directory creation,
zero-padded version names, artifact storage, overwrite prevention and explicit overwrite,
missing source, invalid area, artifact listing, checksum verification (including
tamper detection), deterministic checksums, path traversal rejection (dataset id,
absolute component, nested traversal), confined JSON reads, archive, delete, cache
cleanup, atomic metadata writes with no leftover temp files.

One POSIX-only permission test is skipped on Windows (`NOT_APPLICABLE` on this platform).

## 6. Known Limitations

- No streaming import pipeline yet (CSV/Excel/Parquet/image import are later milestones).
- `verify_artifact` requires the caller to supply the expected checksum (the repository
  stores it in the version payload).
- Archive target name is the dataset id; re-archiving the same id requires manual cleanup.
