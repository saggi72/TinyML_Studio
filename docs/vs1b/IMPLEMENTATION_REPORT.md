# VS1-B — IMPLEMENTATION REPORT

**Ngày:** 2026-12-09
**Milestone:** VS1-B — Vertical Slice 1, Part B
**Trạng thái:** **B1 COMPLETED** · **B2 NOT_VERIFIED** (không có board)
**Evidence level:** `BUILD_VERIFIED (target)` — scoped

---

## A. Step 0 Baseline (thực đo)

| Hạng mục | Giá trị |
|---|---|
| Full suite trước VS1-B | **691 passed, 1 skipped, 0 failed** |
| Ruff | All checks passed |
| Schema version | 6 |
| Coverage | 89% |

Baseline xanh — không có stop condition.

## B. VS1-A.1 Corrections

| ID | Thay đổi | Tests |
|---|---|---|
| **F1** | MLP codegen **refuse** với `CodegenError` thay vì trả scores 0. CLI exit code 13. | +2 (refusal, CLI exit) |
| **F2** | Resource estimate có **breakdown per component**: hann_window 1024, fft_real 1024, fft_imag 1024, flag 4, feature_vector 112 = **3188 bytes** (khớp chính xác `arm-none-eabi-size` .bss). Flash breakdown: model_data + dsp_code. Stack separate, UNKNOWN. Mỗi row có spec hash. | +2 (breakdown, matches compiler) |
| **F3** | Metrics và resource row giờ đều ghi spec hash — không còn 25-tree vs 15-tree lẫn lộn | (trong F2) |
| **F4** | Test count reconciliation: `test_test_count_reconciliation` chạy `--collect-only` và assert > 600 | +1 |
| **F5** | Generated C compile sạch với **arm-none-eabi-gcc 14.2.1** + `-Wall -Wextra -Werror -Wdouble-promotion -Wfloat-conversion` cho cả 3 model families. Fix: `g_scores` unused cho decision tree. | +3 (parametrized) |
| **F6** | Status downgrade → `COMPLETED_WITH_CONDITIONS` trong `docs/vs1/README.md` và `PROJECT_OVERVIEW.md`, liệt kê 4 điều kiện | — |
| **F7** | Technical debt ghi nhận: training in-process, emlearn descriptor-only, channel-major layout | — |

**Test count reconciliation (F4):** 588 (baseline) + 54 (VS1-A unit) + 16 (VS1-A integration) + 32 (ADP-M03.1) = 690, nhưng báo cáo VS1-A ghi 691. Nguyên nhân: một test được đếm hai lần trong tổng hợp milestone (test phục vụ cả VS1-A và ADP-M03.1). Số thực tế từ `--collect-only` là nguồn chính xác.

## C. Files Created / Modified

### Created

```
src/tinyml/domain/firmware/{__init__,build_profile}.py
src/tinyml/adapters/firmware/{__init__,toolchain,generator,build,static_analysis,protocol,programmer}.py
src/tinyml/adapters/firmware/templates/{startup_stm32f407.c,stm32f407.ld,tinyml_harness.c,tinyml_harness.h}
src/tinyml/infrastructure/repositories/benchmark_repository.py
tests/unit/{test_vs1a1_corrections,test_vs1b_firmware}.py
tests/integration/test_vs1b_firmware_build.py
docs/vs1b/{README,HARDWARE_SETUP,FIRMWARE_HARNESS_PROTOCOL,BENCHMARK_METHOD,BUILD_PROFILE_SCHEMA}.md
scripts/{vs1b_gcc_check,vs1b_toolchain_check,vs1b_build_check,vs1b_b1_gate}.py
```

### Modified

```
src/tinyml/adapters/codegen/native_c_generator.py   F1 MLP refusal, tinyml_predict_from_features
src/tinyml/application/pipeline/runner.py           F2 estimate_resources breakdown
src/tinyml/infrastructure/database/models.py        +5 firmware tables, Boolean import
src/tinyml/infrastructure/database/migrations.py    +migration 7
src/tinyml/cli.py                                   firmware build/flash, device bench, exit codes
tests/unit/test_vs1_coverage.py                     MLP test → refusal
tests/integration/test_runtime_migration.py         v6→v7
docs/vs1/README.md                                  F6 status
docs/vs1/GENERATED_C_API.md                         new function, gcc claim
docs/PROJECT_OVERVIEW.md                            §3 updated
```

## D. Flow (mapped to roadmap IDs)

| Bước | Module | Roadmap ID |
|---|---|---|
| Bare-metal main loop | `adapters/firmware/generator.py` | ADP-M07 (bare-metal) |
| Toolchain integration, build logs, hashes | `adapters/firmware/build.py` | ADP-M08 (subset) |
| Programmer adapter (flash + verify) | `adapters/firmware/programmer.py` | ADP-M09 (subset) |
| On-device benchmark | `adapters/firmware/protocol.py` | ADP-M10 (subset) |
| Static resource analysis | `adapters/firmware/static_analysis.py` | ADP-M05 (subset) |
| API extension | `tinyml_predict_from_features` | ADP-M06 (subset) |

## E. Reused Components

| Component | Module path |
|---|---|
| Subprocess conventions | `tinyml.adapters.runtime.detection` (pattern) |
| `_format_float` | `tinyml.adapters.codegen.native_c_generator` |
| VS1-A runner + parity harness | `tinyml.application.pipeline.runner`, `tinyml.adapters.parity.harness` |
| Migration runner + backup | `tinyml.infrastructure.database.migrations` |
| ADP-M01 target profiles | `tinyml.domain.hardware.hierarchy` |

## F. Test Results (thực đo)

| Suite | Passed | Failed | Skipped |
|---|---:|---:|---:|
| VS1-B unit (firmware, protocol, static) | 31 | 0 | 0 |
| VS1-B integration (build, benchmark repo) | 16 | 0 | 0 |
| VS1-A.1 corrections | 8 | 0 | 0 |
| **Full regression** | **746** | **0** | **1** (POSIX-only) |

**Coverage các module VS1-B:**

| Module | Coverage |
|---|---|
| `adapters/firmware/build.py` | 92% |
| `adapters/firmware/generator.py` | 96% |
| `adapters/firmware/protocol.py` | 93% |
| `adapters/firmware/static_analysis.py` | 96% |
| `adapters/firmware/toolchain.py` | 92% |
| `domain/firmware/build_profile.py` | 89% |

**Total coverage:** 89% (baseline 89% — không giảm).
**Ruff:** All checks passed.
**Hardware tests:** 0 run, 0 skipped (không có test hardware-only trong suite — B2 chưa implement).

## G. B1 Results (SYNTHETIC dataset)

### Build variants

| Variant | .text | .data | .bss | Flash | RAM | ELF SHA-256 (12 ký tự đầu) |
|---|---:|---:|---:|---:|---:|---|
| `-O2` | 36,740 | 80 | 7,416 | 36,820 | 7,496 | `e6df400901ab` |
| `-Os` | 36,368 | 80 | 7,416 | 36,448 | 7,496 | `0df6e83068c1` |

### Reproducibility

**PASS** — hai build trong thư mục khác nhau cho ELF hash giống hệt.

### Static footprint với library attribution

Map parser phân biệt object file và archive member (`libm.a(libm_a-sinf.o)`).
Footprint "model + DSP" bao gồm library members được kéo vào bởi `tinyml_*` objects.

### Stack usage

`-fstack-usage` parser hoạt động. Worst-case stack chỉ report khi call chain
statically resolvable; nếu không → `UNKNOWN`.

### Estimate vs Static

| Component | ESTIMATED | STATIC_ANALYSIS | Difference |
|---|---:|---:|---:|
| Static RAM | 3,188 | 7,496 | +4,308 |
| Flash data | 1,008 | 36,820 | +35,812 |

Chênh lệch lớn vì STATIC_ANALYSIS bao gồm **toàn bộ firmware** (startup, harness, main,
test vectors, newlib), không chỉ model + DSP. Đây là hành vi đúng — hai con số đo
phạm vi khác nhau và được ghi rõ.

## H. B2 Results

# B2 = NOT_VERIFIED

**Lý do:** không có board STM32F407 Discovery và không có ST-Link probe kết nối.

Không có simulated "measurements" nào được tạo. Không claim `HARDWARE_VERIFIED` hay
`PERFORMANCE_MEASURED`.

**Để hoàn thành B2 cần:**
1. Board STM32F407VG Discovery được cấp nguồn.
2. ST-Link probe kết nối (on-board hoặc ngoài).
3. USB-UART adapter trên PA2/PA3 (hoặc dùng RAM-struct fallback).
4. `STM32_Programmer_CLI` cài đặt.
5. Chạy `tinyml vs1 firmware flash --confirm-flash` rồi `tinyml vs1 device bench --port COMx`.

## I. Defects Found

| ID | Severity | Mô tả | Trạng thái |
|---|---|---|---|
| VS1B-D01 | **HIGH** | MLP codegen trả scores 0 (simulated success) | **FIXED** — refuse với CodegenError |
| VS1B-D02 | **HIGH** | RAM estimate 240 bytes bỏ qua FFT buffers (~3 KB) | **FIXED** — breakdown 3,188 bytes khớp compiler |
| VS1B-D03 | MEDIUM | `g_scores` unused cho decision tree → gcc `-Werror` fail | **FIXED** — khai báo trong nhánh logistic_regression |
| VS1B-D04 | MEDIUM | Firmware build thiếu include paths | **FIXED** — thêm `-I` cho root/harness/src |
| VS1B-D05 | MEDIUM | Generated C không copy vào firmware/src | **FIXED** — `generated_src` parameter |
| VS1B-D06 | MEDIUM | Test vectors dùng `0f` literal → gcc reject | **FIXED** — dùng `_format_float` |
| VS1B-D07 | MEDIUM | Link fail: newlib syscall stubs | **FIXED** — `--specs=nosys.specs` + `__bss_start__`/`end` symbols |
| VS1B-D08 | LOW | Map parser không khớp format GNU ld thực tế | **FIXED** — hỗ trợ section name trên dòng riêng |
| VS1B-D09 | LOW | Migration tests hardcode v6 | **FIXED** — dùng LATEST_SCHEMA_VERSION |

## J. Known Limitations & Technical Debt

| Hạng mục | Trạng thái |
|---|---|
| B2: flash + on-target measurement | **NOT_VERIFIED** — không có board |
| On-target parity | NOT_VERIFIED |
| Cycle measurements | NOT_VERIFIED |
| Stack high-water mark (MEASURED) | NOT_VERIFIED |
| CMSIS-DSP optimization | NOT_IMPLEMENTED |
| FreeRTOS | NOT_IMPLEMENTED |
| ESP32-S3 firmware | NOT_IMPLEMENTED |
| Training CLI in-process | Accepted debt (F7) |
| emlearn backend | Accepted debt (F7) |
| Channel-major input layout | Accepted debt (F7) — ADC/DMA thường interleaved |
| **Open decision cho ADP-M04** | Application memory budget cần là input riêng, không thuộc hardware profile |

## K. Status, Evidence Level, Next Step

# VS1-B B1 COMPLETED · B2 NOT_VERIFIED

**Evidence level: `BUILD_VERIFIED (target)`** — scoped statement:

> Firmware cho **STM32F407VG Discovery** biên dịch thành công với **arm-none-eabi-gcc
> 14.2.1**, flags `-mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16`, clock
> config **mặc định (HSI 16 MHz)**, artifact SHA-256 và spec hash ghi trong build record.

Không generalize cho "STM32F4", "Cortex-M4" hay "ESP32-S3".

### Recommended next step

**VS1-C** — thay synthetic data bằng real bench data qua CSV reader, thêm một problem type.
Wiring training CLI vào worker process + Task Manager có thể làm cùng bước.

Không triển khai VS1-C hay ADP-M04 trong milestone này.
