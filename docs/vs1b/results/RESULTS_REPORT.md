# VS1-B — Kết quả thực đo (Phase hiện tại)

**Ngày:** 2026-12-09
**Phase:** VS1-B (bao gồm VS1-A.1 corrections)
**Trạng thái:** B1 COMPLETED · B2 NOT_VERIFIED
**Dataset:** **SYNTHETIC** — mọi số accuracy KHÔNG phải hiệu năng thực tế

---

## 1. Tóm tắt

| Hạng mục | Kết quả |
|---|---|
| Full test suite | **746 passed, 1 skipped, 0 failed** |
| Coverage | **89%** |
| Ruff | All checks passed |
| Schema version | 7 |
| Firmware build | **2/2 variants OK** (-O2, -Os) |
| Reproducibility | **PASS** (ELF hash giống hệt) |
| Host parity | **PASSED** (100% class agreement) |
| On-target (B2) | **NOT_VERIFIED** — không có board |

## 2. Pipeline VS1-A (host)

**Spec:** random forest, 25 trees, max_depth 8, seed 42, window 256/hop 128, 2 channels.

| Metric | Giá trị |
|---|---|
| Accuracy | **1.000** |
| Macro-F1 | **1.000** |
| JSON round-trip agreement | **1.000** |

**Spec hash:** `b25f284e164e7f86…`
**Artifact SHA-256:** `c384f9464e6b117b…`

## 3. Host parity (Python vs C)

| Item | Giá trị |
|---|---|
| Status | **PASSED** |
| Class agreement | **100%** |
| Unexplained mismatches | **0** |
| Max feature error | **3.26e-06** (tolerance 1e-4 … 1e-2) |
| Compiler | MSVC (host DLL) |

## 4. Resource estimate (ESTIMATED, VS1-A.1 F2)

| Component | Bytes |
|---|---:|
| Hann window | 1,024 |
| FFT real buffer | 1,024 |
| FFT imag buffer | 1,024 |
| Hann ready flag | 4 |
| Feature vector (28 features) | 112 |
| **Tổng static RAM** | **3,188** |
| Flash data (model) | 14,938 |
| Stack | UNKNOWN (separate) |
| Code size | UNKNOWN |

## 5. Firmware build (STATIC_ANALYSIS, B1)

| Variant | .text | .data | .bss | Flash | RAM | ELF SHA-256 |
|---|---:|---:|---:|---:|---:|---|
| `-O2` | 15,728 | 80 | 7,416 | 15,808 | 7,496 | `4a917d3b0de7…` |
| `-Os` | 15,336 | 80 | 7,416 | 15,416 | 7,496 | `f28e96c16efb…` |

**Reproducibility:** hai build trong thư mục khác nhau → ELF hash giống hệt.

**Warnings:** cả 3 model families compile sạch với
`-Wall -Wextra -Werror -Wdouble-promotion -Wfloat-conversion`.

## 6. Estimate vs Static

| Component | ESTIMATED | STATIC_ANALYSIS | Ghi chú |
|---|---:|---:|---|
| Static RAM | 3,188 | 7,496 | Static bao gồm startup + harness + main + test vectors + newlib |
| Flash data | 14,938 | 15,808 (O2) | Static bao gồm toàn bộ firmware |

Hai con số đo **phạm vi khác nhau** — ESTIMATED chỉ model + DSP buffers, STATIC_ANALYSIS
là toàn bộ firmware. Không trộn lẫn.

## 7. Compatibility (ADP-M03)

| Target | Status |
|---|---|
| stm32f407-discovery-target | **UNKNOWN** (budget chưa biết — không báo SUPPORTED) |
| esp32s3-devkitc1-target | **UNKNOWN** |

## 8. B2 — NOT_VERIFIED

**Lý do:** không có board STM32F407 Discovery và ST-Link probe.

Không có simulated "measurements". Không claim `HARDWARE_VERIFIED` hay
`PERFORMANCE_MEASURED`.

**Để hoàn thành B2:**
1. Board STM32F407VG Discovery cấp nguồn
2. ST-Link probe kết nối
3. USB-UART adapter trên PA2/PA3 (hoặc RAM-struct fallback)
4. `STM32_Programmer_CLI` cài đặt
5. `tinyml vs1 firmware flash --confirm-flash` → `tinyml vs1 device bench --port COMx`

## 9. Evidence files

| File | Nội dung |
|---|---|
| `pytest_coverage.txt` | Full test run + coverage per module |
| `coverage.json` | Machine-readable coverage |
| `metrics.json` | Training metrics (SYNTHETIC) |
| `parity_report.json` / `.md` | Host parity chi tiết |
| `manifest.json` | Artifact hash, spec hash, resource estimate |
| `static_report_O2.json` / `_Os.json` | Section sizes, map attribution, stack |
| `build_log_O2.txt` / `_Os.txt` | Full compiler output |
| `compatibility/*.json` | ADP-M03 reports per target |

## 10. Scoped statement

> **BUILD_VERIFIED (target)** — firmware cho **STM32F407VG Discovery** biên dịch thành công
> với **arm-none-eabi-gcc 14.2.1**, flags `-mcpu=cortex-m4 -mthumb -mfloat-abi=hard
> -mfpu=fpv4-sp-d16`, clock config **mặc định (HSI 16 MHz)**, artifact SHA-256
> `c384f9464e6b117b…` và spec hash `b25f284e164e7f86…` ghi trong build record.

Không generalize cho "STM32F4", "Cortex-M4" hay "ESP32-S3".
