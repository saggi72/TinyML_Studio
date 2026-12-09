# VS1-A — Vertical Slice 1, Part A: Host-side Training-to-C Pipeline

**Ngày:** 2026-12-09
**Trạng thái:** **COMPLETED_WITH_CONDITIONS** (VS1-A.1 F6) · Evidence level: **BUILD_VERIFIED (host)**

## Điều kiện còn tồn tại

| # | Điều kiện | Ghi chú |
|---|---|---|
| 1 | MLP C forward pass | NOT_IMPLEMENTED — generator refuse (VS1-A.1 F1) |
| 2 | emlearn backend | Chỉ descriptor + detection |
| 3 | Training CLI chạy in-process | Không dùng worker process / Task Manager |
| 4 | Input layout channel-major | ADC/DMA thường interleaved — cần copy hoặc entry point riêng |

---

## 1. Mục đích

VS1-A là nửa host của vertical slice đầu tiên: một đường hẹp đi xuyên suốt từ dữ liệu thô
đến mã C đã được kiểm chứng trên máy host.

```
CSV time-series → windowing + labels → DSP features (Python + C99)
→ classical ML training → model artifact (ADP-M02)
→ Native C code generation → host compile → Python-vs-C parity report
→ resource estimate + compatibility report (ADP-M03)
```

**Không bao gồm:** firmware build cho MCU, flashing, đo trên board — đó là VS1-B.

## 2. Luồng dữ liệu

| Bước | Module | Roadmap ID |
|---|---|---|
| CSV reader | `infrastructure/importing/readers/csv_reader.py` | Phase 02 M05 (CSV only) |
| Windowing + group split | `domain/pipeline/windowing.py` | Phase 03 (subset) |
| DSP features (Python) | `domain/pipeline/dsp.py` | Phase 03 (subset) |
| DSP features (C99) | `adapters/codegen/templates/tinyml_dsp.c` | Phase 03 (subset) |
| Training + JSON export | `application/pipeline/training.py` | Phase 04 (subset) |
| Experiment tracking | `infrastructure/repositories/experiment_repository.py` | Phase 08 (subset) |
| Native C generation | `adapters/codegen/native_c_generator.py` | ADP-M06 (subset) |
| Host parity | `adapters/parity/harness.py` | — |
| Resource estimate | `application/pipeline/runner.py` | ADP-M05 (subset) |
| Compatibility | ADP-M03 `CompatibilityEvaluator` | ADP-M03 |

## 3. Chạy CLI

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe -m tinyml.cli vs1 run `
    --spec path/to/pipeline.yaml `
    --out path/to/deploy_dir `
    --generate-dataset
```

### Output folder

```
deploy_dir/
├── src/                    tinyml_model.c/.h, tinyml_model_data.c/.h, tinyml_dsp.c/.h
├── manifest.json           artifact SHA-256, spec hash, generator version, dataset version
├── metrics.json            accuracy, macro-F1, per-class, confusion matrix
├── parity_report.json/.md  host parity (Python vs C)
├── compatibility/          one report per target profile
└── README.md               how to add files to a firmware project
```

### Exit codes

| Code | Meaning |
|---|---|
| 0 | All gates pass |
| 10 | Spec error |
| 11 | Dataset error |
| 12 | Training error |
| 13 | Codegen error |
| 14 | Parity gate failure |
| 15 | Dependency missing (sklearn or compiler) |

## 4. Parity tolerances

Reference dùng float64, C dùng float32 — nên tolerance định nghĩa **theo từng feature**:

| Feature | Absolute | Relative |
|---|---|---|
| mean, std, rms, min, max, peak_to_peak | 1e-4 | 1e-4 |
| skewness | 1e-3 | 1e-3 |
| kurtosis | 1e-2 | 1e-2 |
| crest_factor | 1e-3 | 1e-3 |
| zero_crossing_rate | 0 (exact) | 0 (exact) |
| FFT band energy | 1e-2 | 1e-2 |

**Class agreement gate:** 100% trên synthetic test set, hoặc mọi mismatch phải được giải
thích là float32 threshold-boundary case (margin < 1e-3).

## 5. Công thức DSP (định nghĩa một lần, dùng chung Python + C)

- `std`, `skewness`, `kurtosis`: **population** convention (chia N).
- `kurtosis`: raw (non-excess); 0.0 khi std == 0.
- `crest_factor` = max(|x|) / rms; 0.0 khi rms == 0.
- `zero_crossing_rate` = số lần đổi dấu / (N - 1).
- FFT band energy: Hann window, real FFT length 256, năng lượng trung bình mỗi bin trong band.

## 6. Synthetic dataset

Generator: `infrastructure/datasets/synthetic.py` — deterministic từ seed, không có binary fixture.

| Class | Đặc điểm |
|---|---|
| normal | base frequency + noise |
| imbalance | amplified 1× harmonic |
| looseness | multiple harmonics |
| bearing | high-frequency bursts |

Mỗi class có nhiều session → group split có ý nghĩa. **Mọi report ghi `DATASET: SYNTHETIC`.**
Không accuracy nào từ đây được trình bày như hiệu năng thực tế.

## 7. Hạn chế

- Chỉ CSV; Excel/Parquet/NPY/image chưa có (M05 IN_PROGRESS).
- Chỉ classical models; không deep learning.
- MLP codegen: C path trả scores 0 (chưa implement forward pass đầy đủ) — JSON path đúng.
- Không conversion, quantization, firmware build.
- Evidence level tối đa: **BUILD_VERIFIED (host)** — không phải MCU build.
- Không đo trên phần cứng thật.

## 8. Tài liệu liên quan

- `PIPELINE_SPEC_SCHEMA.md`
- `MODEL_JSON_SCHEMA.md`
- `GENERATED_C_API.md`
- `docs/adp_m03/README.md` — compatibility framework
- `docs/adp_m02/` — model artifact
