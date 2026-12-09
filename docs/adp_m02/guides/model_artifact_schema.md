# MODEL ARTIFACT SCHEMA GUIDE

**Version:** ADP-M02

---

## 1. Model Artifact

```json
{
  "model_id": "a1b2c3...",
  "model_name": "Vibration Classifier",
  "model_type": "CLASSIFICATION",
  "framework": "pytorch",
  "framework_version": "2.1.0",
  "artifact_format": "CUSTOM_MANIFEST",
  "artifact_version": "1",
  "lifecycle": "INSPECTED",
  "source_experiment_id": null,
  "source_training_run_id": null,
  "artifact_location": "model.bin",
  "artifact_size_bytes": 1024,
  "checksum": "sha256:...",
  "checksum_algorithm": "sha256",
  "input_schema": [...],
  "output_schema": [...],
  "preprocessing_contract_id": null,
  "postprocessing_contract_id": null,
  "operator_manifest": [...],
  "quantization_metadata": {...},
  "resource_metadata": {},
  "validation_status": "NOT_VERIFIED",
  "deployment_status": "NOT_READY",
  "schema_version": 1
}
```

## 2. Input Schema

```json
{
  "input_name": "x",
  "shape": [1, 128],
  "dtype": "FLOAT32",
  "layout": "NWC",
  "semantic_type": "FEATURE_VECTOR",
  "unit": null,
  "optional": false,
  "dynamic_dimensions": [],
  "normalization": {},
  "metadata": {}
}
```

Shapes: `[1, 10]`, `[1, 224, 224, 3]`, `[1, 1, 128]`, or `[-1, 10]` for dynamic batch.
A batch dimension is never assumed.

## 3. Output Schema

```json
{
  "output_name": "y",
  "shape": [1, 3],
  "dtype": "FLOAT32",
  "semantic_type": "CLASS_PROBABILITIES",
  "layout": null,
  "postprocessing": {},
  "metadata": {}
}
```

Semantic types: `CLASS_PROBABILITIES`, `CLASS_LABEL`, `REGRESSION_VALUE`, `ANOMALY_SCORE`,
`BOUNDING_BOX`, `SEGMENTATION_MASK`, `TIME_SERIES_FORECAST`, `FEATURE_VECTOR`,
`RAW_SIGNAL`, `IMAGE`, `CUSTOM`.

## 4. Operator

```json
{
  "operator_id": "op1",
  "operator_name": "Conv2D",
  "domain": "default",
  "version": "1",
  "input_types": ["FLOAT32"],
  "output_types": ["FLOAT32"],
  "attributes": {"stride": [1, 1]},
  "tensor_shapes": [[1, 3, 224, 224]],
  "dtype": "FLOAT32",
  "quantization": {},
  "source_node_name": "conv1"
}
```

## 5. Quantization

```json
{
  "quantization_type": "INT8",
  "input_scale": 0.0078125,
  "input_zero_point": -128,
  "output_scale": 0.0235294,
  "output_zero_point": 0,
  "tensor_quantization": [],
  "per_channel": false,
  "quantized_dtype": "INT8",
  "calibration_dataset_reference": null,
  "calibration_method": null,
  "quantization_version": "1"
}
```

Parameters are never invented. Missing values stay `null`.

## 6. Native Manifest (CUSTOM_MANIFEST)

The only format with a working inspector in ADP-M02:

```json
{
  "inputs": [
    {"input_name": "x", "shape": [1, 128], "dtype": "FLOAT32"}
  ],
  "outputs": [
    {"output_name": "y", "shape": [1, 3], "dtype": "FLOAT32",
     "semantic_type": "CLASS_PROBABILITIES"}
  ],
  "operators": [
    {"operator_id": "op1", "operator_name": "MatMul"}
  ],
  "quantization": {"quantization_type": "NONE"}
}
```

## 7. Format Support

| Format | Status |
|---|---|
| CUSTOM_MANIFEST | SUPPORTED (inspection) |
| ONNX | DEPENDENCY_MISSING |
| TFLITE, TFLITE_MICRO, TF_SAVEDMODEL, PYTORCH_EXPORT, NATIVE_C, NATIVE_CPP, CLASSICAL_NATIVE | NOT_IMPLEMENTED |

## 8. Storage Layout

```
<project>/artifacts/models/<model_id>/versions/v0001/
    manifest.json
    model.bin
    preprocessing.json
    postprocessing.json
    operators.json
    quantization.json
    validation/validation_report.json
```

## 9. Rules

| Rule | Detail |
|---|---|
| Immutability | Released version bytes never change; create a new version |
| Checksum | SHA-256 recorded per version |
| No overwrite | Storage refuses to overwrite without `overwrite=True` |
| No code execution | Inspectors never execute model code |
| No pickle | Untrusted pickle is never deserialized |
| Unknown | Use `null`; never invent values |
