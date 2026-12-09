# PHASE 02 — M04 ADAPTER CONTRACT

**Date:** 2026-12-08
**Scope:** DataReader port, format detection, adapter registry

---

## 1. DataReader Port

`domain/importing/reader.py` — framework-free contract.

| Method | Input | Output |
|---|---|---|
| `inspect()` | `InspectRequest(path)` | `InspectResult(path, format_id, size_bytes, properties)` |
| `preview()` | `PreviewRequest(path, max_rows)` | `PreviewResult(path, columns, rows, truncated)` |
| `read()` | `ReadRequest(path, chunk_size, options)` + `check_cancelled` | `Iterator[ReadBatch]` |
| `get_schema()` | `SchemaRequest(path)` | `DatasetSchema` |

`ReadBatch(columns, rows)` is the normalized result: no Pandas/NumPy objects cross the
port. Streaming is supported by yielding batches.

### Adapter metadata

| Field | Meaning |
|---|---|
| `format_id` | Unique format identifier (`"csv"`, `"parquet"`, ...) |
| `supported_extensions` | Lowercase extensions with dot |
| `reader_version` | Implementation version |
| `capabilities` | Free-form capability flags |
| `dependencies` | Required packages |
| `status` | `AVAILABLE`, `DEPENDENCY_MISSING`, `DISABLED`, `NOT_IMPLEMENTED`, `NOT_SUPPORTED` |
| `test_only` | `True` for TEST_ONLY readers |

### Rules for implementations

- Never modify source files.
- Report the actual detected format.
- Support cancellation checkpoints between batches.
- Never execute stored files; never use pickle for untrusted input.

## 2. Format Detection

`domain/importing/detection.py` — `FormatDetectorPort.detect(path)` returns
`FormatDetectionResult(path, category, format_id, candidate_formats, evidence, properties)`.

| Category | Meaning |
|---|---|
| `DETECTED` | A format was identified |
| `AMBIGUOUS` | Extension and signature disagree |
| `UNSUPPORTED` | No known candidate |
| `CORRUPTED` | Empty file or binary content with a text extension |
| `UNKNOWN` | Missing, unreadable or non-file path |

`infrastructure/importing/format_detector.py` — `FileFormatDetector`:

- Reads at most 512 bytes for signature inspection.
- Combines extension candidates, magic signatures and accessibility checks.
- Returns evidence entries explaining the decision.
- Accepts `extra_candidates` so adapter capability information can extend the table
  without modifying built-in candidates.
- Never trusts the extension alone; never renames files.

## 3. Adapter Registry

`domain/importing/registry.py` — `ReaderAdapterRegistry` (dependency-injected, never a
global singleton).

| Operation | Behavior |
|---|---|
| `register(info, factory=..., instance=...)` | Rejects duplicate `format_id`; requires factory or instance |
| `resolve(format_id)` | Returns a cached reader; raises for missing/disabled/dependency-missing/unavailable |
| `unregister(format_id)` | Removes a registration |
| `get_info(format_id)` | Returns adapter metadata |
| `list_adapters()` | Sorted by `format_id` |
| `supports_extension(ext)` | Available adapters for an extension |

## 4. TEST_ONLY Reader

`infrastructure/importing/test_reader.py` — `TestOnlyReader`:

- `format_id = "test_only"`, extension `.testdata`.
- Treats each non-empty line as one string column row.
- `__test__ = False` so pytest does not collect it.
- **Never registered in the application bootstrap.**
- Supports `fail_on_read=True` for failure-injection tests.

## 5. M05 Readiness

M05 adds production readers by implementing `DataReader` and registering an `AdapterInfo`
with the appropriate status. No core changes are required.
