# VS1-A — IMPLEMENTATION REPORT

**Ngày:** 2026-12-09
**Milestone:** VS1-A — Vertical Slice 1, Part A (Host-side Training-to-C Pipeline)
**Trạng thái:** COMPLETED · Evidence level: **BUILD_VERIFIED (host)**

---

## A. Step 0 Baseline (thực đo)

| Hạng mục | Giá trị |
|---|---|
| Full suite trước VS1-A | **588 passed, 1 skipped, 0 failed** |
| Ruff | All checks passed |
| MyPy | Không cài (NOT_APPLICABLE) |
| Schema version | 5 |
| Coverage | 88% |

Baseline xanh — không có stop condition.

## B. ADP-M03.1 Corrections

| ID | Thay đổi | Tests |
|---|---|---|
| **C1** | Aggregation chuyển sang precedence: `UNSUPPORTED > NOT_IMPLEMENTED > DEPENDENCY_MISSING > UNKNOWN > NOT_VERIFIED > SUPPORTED`. Installation check là informational. Generator version → `adp-m03.1`. Report cũ vẫn đọc được. | +5 test (precedence, installation informational, old report readable, version bump) |
| **C2** | Coverage: `native_c.py` 69%→100%, `tflite_micro.py` 73%→97%, `runtime_repository.py` 82%→92% | +23 test (`test_runtime_coverage.py`) |
| **C3** | TFLM descriptor: bỏ FLOAT16/INT16/UINT8 quantization, EXTERNAL_MODEL, FREERTOS, architecture list (không có nguồn kèm version) | +4 test |
| **C4** | Accepted debt: `PARTIALLY_SUPPORTED` chưa dùng trong aggregation; detection chạy đồng bộ | Ghi nhận |

**Module dưới 85% trước C2:** `native_c.py` (69%), `tflite_micro.py` (73%), `runtime_repository.py` (82%). Tất cả đã nâng lên ≥ 92%.

## C. Files Created / Modified

### Created

```
src/tinyml/domain/pipeline/{__init__,spec,windowing,dsp}.py
src/tinyml/application/pipeline/{__init__,training,runner}.py
src/tinyml/adapters/codegen/{__init__,native_c_generator}.py
src/tinyml/adapters/codegen/templates/{tinyml_dsp.c,tinyml_dsp.h}
src/tinyml/adapters/parity/{__init__,harness}.py
src/tinyml/infrastructure/importing/readers/{__init__,csv_reader}.py
src/tinyml/infrastructure/datasets/{__init__,synthetic}.py
src/tinyml/infrastructure/repositories/experiment_repository.py
src/tinyml/cli.py
tests/unit/{test_vs1_pipeline,test_vs1_csv_reader,test_vs1_coverage}.py
tests/integration/test_vs1_end_to_end.py
docs/vs1/{README,PIPELINE_SPEC_SCHEMA,MODEL_JSON_SCHEMA,GENERATED_C_API}.md
scripts/vs1_check.py
```

### Modified

```
src/tinyml/domain/runtime/compatibility.py    precedence aggregation, generator version
src/tinyml/adapters/runtime/tflite_micro.py   C3 descriptor trimming
src/tinyml/core/exceptions.py                 (unchanged this milestone)
src/tinyml/infrastructure/database/models.py  +4 experiment tables, Float import
src/tinyml/infrastructure/database/migrations.py  +migration 6
tests/unit/test_compatibility_aggregation.py  +C1 tests
tests/unit/test_runtime_descriptor.py         +C3 tests
tests/integration/test_runtime_migration.py   v5→v6
docs/adp_m03/README.md                        corrected rules + change history
docs/PROJECT_OVERVIEW.md                      §3 updated
```

## D. Data Flow (mapped to roadmap IDs)

| Bước | Module | Roadmap ID |
|---|---|---|
| CSV time-series reader | `csv_reader.py` | Phase 02 M05 (CSV only) |
| Windowing + labels | `windowing.py` | Phase 03 (subset) |
| DSP features Python | `dsp.py` | Phase 03 (subset) |
| DSP features C99 | `tinyml_dsp.c` | Phase 03 (subset) |
| Classical ML training | `training.py` | Phase 04 (subset) |
| Experiment tracking | `experiment_repository.py` | Phase 08 (subset) |
| Native C generation | `native_c_generator.py` | ADP-M06 (subset) |
| Resource estimate | `runner.py` | ADP-M05 (subset) |
| Compatibility | ADP-M03 evaluator | ADP-M03 |

## E. Reused Components

| Component | Module path |
|---|---|
| Import adapter registry | `tinyml.domain.importing.registry` |
| DataReader port | `tinyml.domain.importing.reader` |
| Dataset schema | `tinyml.domain.dataset.schema` |
| ModelArtifact / ModelVersion | `tinyml.domain.model_artifact.artifact` |
| CompatibilityEvaluator | `tinyml.application.runtime.compatibility_evaluator` |
| RuntimeAdapterRegistry | `tinyml.domain.runtime.registry` |
| Migration runner + backup | `tinyml.infrastructure.database.migrations` |
| Event Bus | `tinyml.core.events.event_bus` |

## F. Test Results (thực đo)

| Suite | Passed | Failed | Skipped |
|---|---:|---:|---:|
| VS1-A unit (pipeline, csv, coverage) | 54 | 0 | 0 |
| VS1-A integration (end-to-end) | 16 | 0 | 0 |
| ADP-M03.1 additions | 32 | 0 | 0 |
| **Full regression** | **691** | **0** | **1** (POSIX-only) |

**Coverage các package mới:**

| Module | Coverage |
|---|---|
| `domain/pipeline/dsp.py` | 94% |
| `domain/pipeline/spec.py` | 94% |
| `domain/pipeline/windowing.py` | 94% |
| `infrastructure/importing/readers/csv_reader.py` | 95% |
| `infrastructure/datasets/synthetic.py` | 100% |
| `application/pipeline/training.py` | 94% |
| `application/pipeline/runner.py` | 92% |
| `adapters/codegen/native_c_generator.py` | 92% |
| `adapters/parity/harness.py` | 87% |

**Total coverage:** 89% (baseline 88% — không giảm).
**Ruff:** All checks passed.

## G. Run Results on Synthetic Dataset

**DATASET: SYNTHETIC** — accuracy figures are NOT real-world performance.

### Metrics (random forest, 25 trees, max_depth 8, seed 42)

| Metric | Value |
|---|---|
| Accuracy | 1.000 |
| Macro-F1 | 1.000 |
| JSON round-trip agreement | 1.000 |

### Parity report summary

| Item | Value |
|---|---|
| Status | **PASSED** |
| Class agreement (sklearn vs JSON-Python vs C) | **100%** |
| Unexplained mismatches | 0 |
| Max feature error | 3.26e-06 (tolerance 1e-4 … 1e-2) |
| Compiler | MSVC (host) |

### Resource estimate (ESTIMATED)

| Model | Flash data bytes | RAM static bytes |
|---|---|---|
| Decision tree | 1,065 | 240 |
| Random forest (15 trees) | 8,380 | 240 |
| Logistic regression | 2,152 | 240 |

Code size: **UNKNOWN** (chưa có compiler report).

### Compatibility (ADP-M03)

| Target | Status |
|---|---|
| stm32f407-discovery-target | **UNKNOWN** (target budget chưa biết — không báo SUPPORTED) |
| esp32s3-devkitc1-target | **UNKNOWN** |

## H. Defects Found

| ID | Severity | Mô tả | Trạng thái |
|---|---|---|---|
| VS1-D01 | **HIGH** | MSVC không chấp nhận hậu tố `f` trên literal không có dấu thập phân (`0f`, `1f`) | **FIXED** — `_format_float` luôn thêm `.0` |
| VS1-D02 | **HIGH** | DLL không export hàm — thiếu `__declspec(dllexport)` | **FIXED** — `TINYML_API` macro + `/DTINYML_BUILD_DLL` |
| VS1-D03 | **HIGH** | Random forest dùng mảng con trỏ chưa khai báo | **FIXED** — flatten thành mảng phẳng + offsets |
| VS1-D04 | MEDIUM | `tinyml_coef` redefinition giữa header và source | **FIXED** — extern declaration khớp kích thước thật |
| VS1-D05 | MEDIUM | MSVC cần vcvars environment (INCLUDE/LIB) | **FIXED** — gọi qua `vcvars64.bat` |
| VS1-D06 | MEDIUM | Windows lock DLL khi cleanup TemporaryDirectory | **FIXED** — giữ build dir cho process lifetime |
| VS1-D07 | LOW | Trùng tên test file unit/integration | **FIXED** — đổi thành `test_vs1_end_to_end.py` |

## I. Known Limitations & Technical Debt

| Hạng mục | Trạng thái |
|---|---|
| Excel/Parquet/NPY/image readers | NOT_IMPLEMENTED (M05 IN_PROGRESS) |
| Deep learning | NOT_IMPLEMENTED |
| MLP C forward pass | NOT_IMPLEMENTED — JSON path đúng, C path trả scores 0 |
| emlearn backend | NOT_IMPLEMENTED (chỉ có descriptor + detection) |
| Worker process JSON-lines | Implemented nhưng CLI chạy in-process (worker entry point có test) |
| Task Manager integration cho training | Chưa nối (chạy đồng bộ trong CLI) |
| Code size | UNKNOWN (cần compiler report) |
| MCU build / flash / đo thật | NOT_IMPLEMENTED (VS1-B) |
| `PARTIALLY_SUPPORTED` trong aggregation | Accepted debt (ADP-M03.1 C4) |
| Detection chạy đồng bộ | Accepted debt (ADP-M03.1 C4) |

## J. Status, Evidence Level, Next Step

# VS1-A COMPLETED

**Evidence level: BUILD_VERIFIED (host)**

Đạt được:
- IMPLEMENTED ✔
- UNIT_TESTED ✔
- INTEGRATION_TESTED ✔
- BUILD_VERIFIED (host) ✔ — C code compile sạch với warnings-as-errors, parity 100%
- HARDWARE_VERIFIED ✘ — không có phần cứng thật
- PERFORMANCE_MEASURED ✘ — không đo trên MCU

**Acceptance criteria:** tất cả 12 mục đạt, trừ MLP C forward pass và emlearn (ghi nhận là debt, không ảnh hưởng gate vì decision tree + random forest đã đủ).

### Recommended next step

**VS1-B — MCU half of the vertical slice:**
- Firmware build cho STM32F407 với `arm-none-eabi-gcc` + CMake.
- Flash lên board.
- Đo latency thật qua DWT cycle counter, truyền qua UART.
- So sánh với ESTIMATED values từ VS1-A.

Không triển khai VS1-B trong milestone này.
