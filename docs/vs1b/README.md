# VS1-B — Vertical Slice 1, Part B: Firmware Build & On-Target Measurement

**Ngày:** 2026-12-09
**Trạng thái:** **B1 COMPLETED** · **B2 NOT_VERIFIED** (không có board)
**Evidence level:** `BUILD_VERIFIED (target)` — scoped, xem §5

---

## 1. Mục đích

VS1-B đưa mã C đã verify trên host (VS1-A) lên ARM Cortex-M4 và tạo bằng chứng thật:

```
generated C (VS1-A) → firmware harness → cross-compile (arm-none-eabi-gcc)
→ static analysis (size, map, stack)                    [B1: không cần board]
→ flash → run embedded test vectors → UART readout
→ on-target parity + cycle measurements                 [B2: cần board]
→ ESTIMATED vs STATIC_ANALYSIS vs MEASURED comparison
```

## 2. Luồng dữ liệu

| Bước | Module | Roadmap ID |
|---|---|---|
| Bare-metal main loop | `adapters/firmware/generator.py` | ADP-M07 (bare-metal) |
| Toolchain integration, build logs, hashes | `adapters/firmware/build.py` | ADP-M08 (subset) |
| Programmer adapter (flash + verify) | `adapters/firmware/programmer.py` | ADP-M09 (subset) |
| On-device benchmark | `adapters/firmware/protocol.py` | ADP-M10 (subset) |
| Static resource analysis | `adapters/firmware/static_analysis.py` | ADP-M05 (subset) |
| API extension | `tinyml_predict_from_features` | ADP-M06 (subset) |

## 3. Chạy B1 (không cần board)

```powershell
$env:PYTHONPATH = "src"

# 1. Chạy pipeline VS1-A để sinh C
.venv\Scripts\python.exe -m tinyml.cli vs1 run --spec spec.yaml --out deploy --generate-dataset

# 2. Build firmware (cả 2 variant)
.venv\Scripts\python.exe -m tinyml.cli vs1 firmware build --out deploy --variant O2
.venv\Scripts\python.exe -m tinyml.cli vs1 firmware build --out deploy --variant Os

# 3. Flash (dry-run mặc định)
.venv\Scripts\python.exe -m tinyml.cli vs1 firmware flash --out deploy
.venv\Scripts\python.exe -m tinyml.cli vs1 firmware flash --out deploy --confirm-flash
```

### Exit codes

| Code | Meaning |
|---|---|
| 0 | OK |
| 10 | Spec error |
| 11 | Dataset error |
| 12 | Training error |
| 13 | Codegen error |
| 14 | Parity gate failure |
| 15 | Dependency missing |
| 16 | Build error |
| 17 | Static analysis error |
| 18 | Flash error |
| 19 | Device error |

## 4. B1 kết quả thực đo

| Variant | .text | .data | .bss | Flash | RAM |
|---|---:|---:|---:|---:|---:|
| `-O2` | 36,740 | 80 | 7,416 | 36,820 | 7,496 |
| `-Os` | 36,368 | 80 | 7,416 | 36,448 | 7,496 |

**Reproducibility:** hai build trong thư mục khác nhau cho **ELF hash giống hệt**.

**Warnings:** cả 3 model families compile sạch với
`-Wall -Wextra -Werror -Wdouble-promotion -Wfloat-conversion`.

## 5. Scoped statement

> **BUILD_VERIFIED (target)** — firmware cho **STM32F407VG Discovery** biên dịch thành công
> với **arm-none-eabi-gcc 14.2.1**, flags `-mcpu=cortex-m4 -mthumb -mfloat-abi=hard
> -mfpu=fpv4-sp-d16`, clock config **mặc định (HSI 16 MHz)**, artifact SHA-256 và spec hash
> ghi trong build record.

**Không** generalize cho "STM32F4", "Cortex-M4" hay "ESP32-S3".

## 6. Hạn chế

| Hạng mục | Trạng thái |
|---|---|
| B2: flash thật + đo trên board | **NOT_VERIFIED** — không có board |
| On-target parity | NOT_VERIFIED |
| Cycle measurements | NOT_VERIFIED |
| Stack high-water mark (MEASURED) | NOT_VERIFIED |
| CMSIS-DSP optimization | NOT_IMPLEMENTED |
| FreeRTOS | NOT_IMPLEMENTED |
| ESP32-S3 firmware | NOT_IMPLEMENTED |

## 7. Tài liệu liên quan

- **`results/`** — **kết quả thực đo của phase này** (evidence files + báo cáo tổng hợp)
- `HARDWARE_SETUP.md` — tools, wiring, UART route
- `FIRMWARE_HARNESS_PROTOCOL.md` — frame format
- `BENCHMARK_METHOD.md` — timing methodology
- `BUILD_PROFILE_SCHEMA.md` — build profile fields
- `docs/vs1/` — VS1-A host pipeline
