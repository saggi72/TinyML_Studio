# MODEL IMPORT / EXPORT GUIDE

**Version:** ADP-M02

---

## 1. Import a Model

```python
from pathlib import Path

model, version = model_artifact_manager.import_model(
    source_path=Path("exports/model.json"),
    model_format="CUSTOM_MANIFEST",
    project_path=project.project_path,
    model_name="Vibration Classifier",
    model_type=ModelType.CLASSIFICATION,
    framework="pytorch",
)
```

Import performs:

1. Format declaration check (unknown formats are rejected).
2. Model identity creation.
3. Versioned storage (`artifacts/models/<model_id>/versions/v0001/`).
4. SHA-256 checksum.
5. Manifest write.
6. `model.artifact.imported` event.

## 2. Inspect

```python
result = model_inspection_service.inspect_model(
    model.model_id, version.version, project.project_path
)
print(result.input_schema[0].shape)   # (1, 128)
print(result.operators.operator_names)  # ('MatMul',)
```

Inspection updates the model's schemas, operators and quantization metadata, and moves
the lifecycle to `INSPECTED`.

## 3. Validate Integrity

```python
ok = model_artifact_manager.validate_artifact_integrity(
    model.model_id, version.version, project.project_path
)
```

Returns `False` when the stored file no longer matches the recorded checksum.

## 4. Create a New Version

```python
version2 = model_artifact_manager.create_version(
    model.model_id,
    Path("exports/model_v2.json"),
    project.project_path,
    changelog="retrained with more data",
)
```

Version 2 records `parent_version=1`. Released version bytes never change.

## 5. Lineage

```python
lineage = model_version_service.get_lineage(model.model_id)
# [{"version": 1, "parent_version": None, ...},
#  {"version": 2, "parent_version": 1, ...}]
```

## 6. Export

```python
model_artifact_manager.export_manifest(model.model_id, 1, Path("out/manifest.json"))
deployment_contract_service.export_contract(contract, Path("out/contract.json"))
preprocessing_service.export_contract(contract, Path("out/preprocessing.json"))
```

## 7. Error Handling

| Error code | Meaning |
|---|---|
| `MODEL_IMPORT_SOURCE_MISSING` | Source file does not exist |
| `MODEL_FORMAT_UNKNOWN` | Format not declared |
| `MODEL_NOT_FOUND` | Model id does not exist |
| `MODEL_VERSION_NOT_FOUND` | Version does not exist |
| `MODEL_VERSION_DUPLICATE` | Version already exists |
| `MODEL_VERSION_IMMUTABILITY_VIOLATION` | Checksum changed |
| `MODEL_STORAGE_PATH_TRAVERSAL` | Path escapes the storage root |
| `MODEL_STORAGE_EXISTS` | Refusing to overwrite |
| `MODEL_INSPECTOR_NOT_FOUND` | No inspector for the format |
| `MODEL_INSPECTOR_DEPENDENCY_MISSING` | Inspector dependency absent |
| `MODEL_COMPATIBILITY_NOT_COMPUTED` | Attempt to claim COMPATIBLE |

## 8. Security Notes

- Model artifacts are untrusted data until inspected.
- No code execution during import or inspection.
- No pickle deserialization.
- Path traversal is rejected.
- Overwrites require explicit `overwrite=True`.

## 9. Limitations

- Only `CUSTOM_MANIFEST` can be inspected in ADP-M02.
- ONNX requires the optional `onnx` package and is not implemented yet.
- No conversion between formats.
