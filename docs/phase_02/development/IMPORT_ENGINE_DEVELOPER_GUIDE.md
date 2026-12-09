# IMPORT ENGINE DEVELOPER GUIDE

**Version:** M04 (Phase 02)
**Audience:** Developers adding format readers (M05) or integrating the import engine

---

## 1. Quick Start

```python
from pathlib import Path
from tinyml.application.importing.import_service import ImportService
from tinyml.domain.dataset import DatasetType
from tinyml.domain.importing import ImportRequest

request = ImportRequest(
    project_id=project.project_id,
    source_files=(Path("data.csv"),),
    dataset_name="Sensor Data",
    dataset_type=DatasetType.TABULAR,
)

# Optional: inspect and preview before importing
detections = import_service.inspect_import(request)
previews = import_service.preview_import(request, max_rows=5)

# Execute (runs on the task manager; GUI stays responsive)
job = import_service.submit_import(request, project.project_path)

# Poll status (or subscribe to events)
status = import_service.get_import_status(request.import_id)
result = import_service.get_import_result(request.import_id)
```

## 2. Adding a Production Reader (M05)

1. Implement `DataReader` in `infrastructure/importing/readers/`:

```python
from tinyml.domain.importing.reader import DataReader, InspectRequest, InspectResult, ...

class CsvReader(DataReader):
    format_id = "csv"
    supported_extensions = (".csv",)
    reader_version = "1.0.0"

    def inspect(self, request: InspectRequest) -> InspectResult: ...
    def preview(self, request: PreviewRequest) -> PreviewResult: ...
    def read(self, request: ReadRequest, *, check_cancelled=None): ...
    def get_schema(self, request: SchemaRequest) -> DatasetSchema: ...
```

2. Register it in the bootstrap (or a plugin):

```python
registry.register(
    AdapterInfo(
        format_id="csv",
        supported_extensions=(".csv",),
        reader_version="1.0.0",
        capabilities=frozenset({"preview", "read"}),
        dependencies=("pandas",),
    ),
    factory=CsvReader,
)
```

3. If the extension is not in the built-in detector table, extend the detector:

```python
FileFormatDetector(extra_candidates={".csv": "csv"})
```

4. Add tests: detection, preview, read batches, schema, cancellation, failure paths.

## 3. Rules

- Never modify source files.
- Never execute stored files; never use pickle for untrusted input.
- Return normalized `ReadBatch` objects — no Pandas/NumPy objects across the port.
- Call `check_cancelled()` between batches.
- Report the actual format; do not guess.
- Mark test-only readers with `test_only=True` and `__test__ = False`.

## 4. Events

Subscribe to import lifecycle events:

```python
event_bus.subscribe("dataset.import.completed", on_completed)
event_bus.subscribe("dataset.import.failed", on_failed)
event_bus.subscribe("dataset.import.stage_changed", on_stage)
```

Payloads include `import_id`, `job_id`, `project_id`; stage events include `stage` and
`progress`.

## 5. Cancellation

```python
import_service.cancel_import(import_id)  # cooperative
```

- Accepted in PENDING, INSPECTING, READY, IMPORTING.
- Not accepted in COMMITTING (consistency operations are not interrupted).
- CANCELLED is emitted only after cleanup completes.

## 6. Recovery

```python
records = import_service.inspect_recovery(project.project_path)
for record in records:
    print(record.import_id, record.stage, record.recoverable)

import_service.discard_recovery(project.project_path, import_id)
```

## 7. Testing Pattern

Use real temporary directories and SQLite. The TEST_ONLY reader is available for
framework tests:

```python
from tinyml.infrastructure.importing.test_reader import TEST_FORMAT_ID, TestOnlyReader

registry.register(
    AdapterInfo(
        format_id=TEST_FORMAT_ID,
        supported_extensions=(".testdata",),
        reader_version="0.0.1-test",
        test_only=True,
    ),
    factory=TestOnlyReader,
)
detector = FileFormatDetector(extra_candidates={".testdata": TEST_FORMAT_ID})
```

## 8. Common Pitfalls

| Pitfall | Fix |
|---|---|
| Detector returns UNSUPPORTED for a new extension | Pass `extra_candidates` |
| Reader returns rows with wrong width | `ReadBatch` validates row width |
| Cancellation never fires | Call `check_cancelled()` between batches |
| Import reports COMPLETED without data | Check the pipeline stages; never bypass `_finalize_storage` |
| Staging left behind | Cleanup runs before terminal state; check `inspect_recovery` |
