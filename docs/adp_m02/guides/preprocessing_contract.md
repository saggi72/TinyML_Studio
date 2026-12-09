# PREPROCESSING CONTRACT GUIDE

**Version:** ADP-M02

---

## 1. Why It Matters

A model trained on standardized features will produce garbage if inference feeds raw
values. The preprocessing contract guarantees that inference-time input has the same
semantics as training/evaluation data.

## 2. Structure

```json
{
  "contract_id": "c1...",
  "version": 1,
  "input_schema": {"input_name": "raw", "shape": [1, 128], "dtype": "FLOAT32"},
  "operations": [...],
  "output_schema": {"input_name": "model_in", "shape": [1, 128], "dtype": "FLOAT32"},
  "implementation_type": "python",
  "source_reference": "training/preprocess.py",
  "checksum": "sha256:...",
  "validation_status": "NOT_VERIFIED"
}
```

## 3. Operations

Every operation carries its parameters. A bare operation name is never sufficient.

### Standardization

```json
{
  "operation_id": "op1",
  "operation_type": "STANDARDIZATION",
  "input_shape": [1, 128],
  "output_shape": [1, 128],
  "parameters": {"mean": [0.5, ...], "std": [0.2, ...]},
  "dtype": "FLOAT32",
  "implementation_reference": "preprocess.py:standardize",
  "version": "1"
}
```

### Min-Max Scaling

```json
{
  "operation_type": "MIN_MAX_SCALING",
  "parameters": {"minimum": [0.0], "maximum": [1.0], "output_range": [0.0, 1.0]}
}
```

### Windowing

```json
{
  "operation_type": "WINDOWING",
  "parameters": {"window_size": 128, "stride": 64, "padding": "none"}
}
```

### FFT

```json
{
  "operation_type": "FFT",
  "parameters": {"transform_length": 256, "normalization": "ortho"}
}
```

### Image Resize

```json
{
  "operation_type": "IMAGE_RESIZE",
  "parameters": {
    "input_width": 640, "input_height": 480,
    "output_width": 224, "output_height": 224,
    "interpolation": "bilinear"
  }
}
```

### Color Conversion

```json
{
  "operation_type": "COLOR_CONVERSION",
  "parameters": {"source_space": "BGR", "target_space": "RGB", "channel_order": "CHW"}
}
```

## 4. Required Parameters

| Operation | Required parameters |
|---|---|
| STANDARDIZATION | mean, std |
| NORMALIZATION | mean, std |
| MIN_MAX_SCALING | minimum, maximum, output_range |
| WINDOWING | window_size, stride, padding |
| FFT | transform_length, normalization |
| IMAGE_RESIZE | input_width, input_height, output_width, output_height, interpolation |
| COLOR_CONVERSION | source_space, target_space, channel_order |
| FEATURE_SELECTION | indices |
| RESHAPING | target_shape |
| FILTERING | filter_type, parameters |
| RMS | window_size |
| ENCODING | scheme |

## 5. Validation

`ContractValidator.validate_preprocessing()` checks:

1. Parameter completeness per operation.
2. Shape chain: contract input → each operation → contract output.
3. Contract output vs model input (shape and dtype).

A dtype mismatch (e.g. preprocessing produces FLOAT32 but model expects INT8) is an
**error** requiring an explicit quantization stage — never a silent conversion.

## 6. Postprocessing

Postprocessing operations: `ARGMAX`, `THRESHOLD`, `DEQUANTIZATION`, `SOFTMAX`,
`BOUNDING_BOX_DECODE`, `LABEL_MAPPING`, `OUTPUT_SCALING`, `CUSTOM`.

Model output is never assumed to be the final result.

## 7. Example Workflow

```python
contract = PreprocessingContract(
    input_schema=ModelInputSchema(input_name="raw", shape=(1, 128), dtype=DType.FLOAT32),
    operations=[
        PreprocessingOperation(
            operation_id="op1",
            operation_type=OperationType.STANDARDIZATION,
            parameters={"mean": [0.0] * 128, "std": [1.0] * 128},
            output_shape=(1, 128),
            dtype=DType.FLOAT32,
        )
    ],
    output_schema=ModelInputSchema(input_name="model_in", shape=(1, 128), dtype=DType.FLOAT32),
)
preprocessing_service.create_contract(contract)
result = preprocessing_service.validate_contract(contract, model.input_schema)
```

## 8. Limitations

- No execution engine for contracts (ADP-M03+).
- No automatic extraction from training code.
- No numerical equivalence testing against training data.
