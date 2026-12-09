# Pipeline Spec Schema

**Version:** VS1-A · schema_version = 1

---

## 1. Ví dụ đầy đủ

```yaml
schema_version: 1
dataset_version_id: synthetic-v1
seed: 42

window:
  window_length: 256
  hop_length: 128
  sample_rate_hz: 1000.0
  channels:
    - channel_a
    - channel_b
  label_policy: majority      # majority | last | any_fault

features:
  features:
    - mean
    - std
    - rms
    - min
    - max
    - peak_to_peak
    - skewness
    - kurtosis
    - crest_factor
    - zero_crossing_rate
  fft_length: 256
  fft_band_edges_hz: [0.0, 100.0, 300.0, 700.0, 1500.0]

model:
  kind: random_forest         # decision_tree | random_forest | logistic_regression | mlp
  hyperparameters:
    n_estimators: 25
    max_depth: 8

target_profile_ids:
  - stm32f407-discovery-target
  - esp32s3-devkitc1-target
```

## 2. Field Reference

| Field | Type | Bắt buộc | Ghi chú |
|---|---|---|---|
| `schema_version` | int | — | Mặc định 1; version khác bị reject |
| `dataset_version_id` | str | ✔ | Tham chiếu dataset version |
| `seed` | int | — | Mặc định 42; ảnh hưởng split + training |
| `window.window_length` | int | ✔ | ≥ 2 samples |
| `window.hop_length` | int | ✔ | ≥ 1 |
| `window.sample_rate_hz` | float | ✔ | > 0 |
| `window.channels` | list[str] | ✔ | Ít nhất 1 channel |
| `window.label_policy` | enum | — | `majority`, `last`, `any_fault` |
| `features.features` | list[str] | — | Tập con của FEATURE_NAMES |
| `features.fft_length` | int | — | Power of two ≥ 4 |
| `features.fft_band_edges_hz` | list[float] | — | 5 entries (4 bands) |
| `model.kind` | enum | ✔ | 4 model families |
| `model.hyperparameters` | dict | — | Theo model kind |
| `target_profile_ids` | list[str] | — | ADP-M01 target ids |

## 3. Hyperparameters theo model

| Model | Hyperparameters |
|---|---|
| `decision_tree` | `max_depth` (mặc định 6) |
| `random_forest` | `n_estimators` (25), `max_depth` (8) |
| `logistic_regression` | `max_iter` (500) |
| `mlp` | `hidden_layers` ((16, 8)), `max_iter` (500) |

## 4. Spec hash

`PipelineSpec.spec_hash()` = SHA-256 của JSON canonical (sorted keys). Cùng spec + dataset
version + seed → cùng artifact hash.

## 5. Validation

| Lỗi | Code |
|---|---|
| Dataset id rỗng | `PIPELINE_SPEC_INVALID` |
| Schema version sai | `PIPELINE_SPEC_SCHEMA_UNSUPPORTED` |
| Window/hop không hợp lệ | `PIPELINE_SPEC_INVALID` |
| Feature không tồn tại | `PIPELINE_SPEC_INVALID` |
| FFT length không phải power of 2 | `PIPELINE_SPEC_INVALID` |
| YAML parse lỗi | `PIPELINE_SPEC_PARSE_ERROR` |

## 6. Mapping sang ADP-M02 PreprocessingContract

| Pipeline spec | PreprocessingContract |
|---|---|
| `window.channels` | `input_schema` |
| `features.features` | `operations` (mỗi feature = 1 operation) |
| `features.fft_band_edges_hz` | operation parameters |
| Normalization (fit on train) | `output_schema` + parameters |

Không tạo contract type thứ hai — dùng ADP-M02 `PreprocessingContract`.
