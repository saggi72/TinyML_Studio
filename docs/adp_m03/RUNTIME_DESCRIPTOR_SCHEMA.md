# Runtime Descriptor Schema

**Version:** ADP-M03 · descriptor_schema_version = 1

---

## 1. Ví dụ đầy đủ

```yaml
descriptor_schema_version: 1
runtime_id: tflite-micro
display_name: TensorFlow Lite Micro (LiteRT for Microcontrollers)
runtime_version_range: ">=2.0"

supported_model_formats:
  - TFLITE
  - TFLITE_MICRO

supported_dtypes:
  - FLOAT32
  - INT8
  - UINT8
  - INT16

supported_quantization:
  - NONE
  - INT8
  - UINT8
  - INT16
  - FLOAT16

operators: []            # để trống nếu không có nguồn chính thức
operator_coverage: UNKNOWN

supported_architectures:
  - ARM Cortex-M4
  - Xtensa LX7

required_cpu_features: []   # FPU / DSP / SIMD

execution_models:
  - BARE_METAL
  - FREERTOS

model_storage_modes:
  - EMBEDDED_MODEL
  - EXTERNAL_MODEL

output_languages:
  - C99
  - C11
  - CPP17

required_toolchain_capabilities: []

python_packages:
  - tflite_micro

external_tools: []

licensing_notes: Apache-2.0 (TensorFlow project)

source:
  source_type: documentation
  source_name: TensorFlow Lite Micro documentation
  source_url: https://ai.google.dev/edge/litert/microcontrollers/overview
  document_version: null
  notes: Operator list not bundled; coverage marked UNKNOWN

verification_state: NOT_VERIFIED

config_schema:
  keys:
    - arena_size_bytes
    - num_threads
  required_keys: []
```

## 2. Field Reference

| Field | Type | Bắt buộc | Ghi chú |
|---|---|---|---|
| `descriptor_schema_version` | int | — | Mặc định 1; version khác bị reject |
| `runtime_id` | str | ✔ | Unique, không rỗng |
| `display_name` | str | ✔ | Tên hiển thị |
| `runtime_version_range` | str | — | Ví dụ `">=2.0"` |
| `supported_model_formats` | list[str] | — | Format id (TFLITE, ONNX, CUSTOM_MANIFEST, ...) |
| `supported_dtypes` | list[str] | — | FLOAT32, INT8, ... |
| `supported_quantization` | list[str] | — | NONE, INT8, FLOAT16, ... |
| `operators` | list[OperatorSupport] | — | Để trống nếu không có nguồn |
| `operator_coverage` | enum | — | VERIFIED / NOT_VERIFIED / UNKNOWN |
| `supported_architectures` | list[str] | — | Tên architecture, không phải tên chip |
| `required_cpu_features` | list[enum] | — | FPU / DSP / SIMD |
| `execution_models` | list[enum] | — | BARE_METAL / FREERTOS |
| `model_storage_modes` | list[enum] | — | EMBEDDED_MODEL / EXTERNAL_MODEL |
| `output_languages` | list[enum] | — | C99 / C11 / CPP17 |
| `required_toolchain_capabilities` | list[str] | — | Ví dụ `arm-none-eabi-gcc` |
| `python_packages` | list[str] | — | Package cần cho detection |
| `external_tools` | list[str] | — | Tool cần cho detection |
| `licensing_notes` | str | — | Text only |
| `source` | SourceRef | — | Provenance |
| `verification_state` | enum | — | VERIFIED / NOT_VERIFIED / UNKNOWN |
| `config_schema` | object | — | keys + required_keys |

## 3. OperatorSupport

```yaml
operators:
  - operator_name: Conv2D
    supported: true
    constraints: "stride <= 2"
    source:
      source_type: documentation
      source_name: Vendor operator list
      document_version: "1.2"
    verification_state: VERIFIED
```

| Field | Type | Ghi chú |
|---|---|---|
| `operator_name` | str | Bắt buộc |
| `supported` | bool \| null | `null` = unknown |
| `constraints` | str | Giới hạn |
| `source` | SourceRef | Provenance |
| `verification_state` | enum | VERIFIED / NOT_VERIFIED / UNKNOWN |

## 4. SourceRef

| Field | Type | Bắt buộc |
|---|---|---|
| `source_type` | str | ✔ |
| `source_name` | str | ✔ |
| `source_url` | str | — |
| `document_version` | str | — |
| `notes` | str | — |

## 5. Validation Policy

- **Unknown top-level keys bị reject** với `RUNTIME_DESCRIPTOR_UNKNOWN_KEYS`.
- Enum không hợp lệ → `ValueError`.
- Thiếu field bắt buộc → `KeyError`.
- `descriptor_schema_version` khác 1 → `RUNTIME_DESCRIPTOR_SCHEMA_UNSUPPORTED`.

## 6. Nguyên tắc

1. Mọi claim phải có `source` + `verification_state`.
2. Không bịa operator list — để trống và đánh dấu `UNKNOWN`.
3. Architecture là capability, không phải tên chip.
4. `NOT_VERIFIED` không bao giờ được nâng thành `SUPPORTED` khi aggregate.
