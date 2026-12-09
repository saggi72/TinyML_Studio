# Benchmark Method (VS1-B)

---

## 1. Evidence labels

| Label | Ý nghĩa | Nguồn |
|---|---|---|
| `ESTIMATED` | Tính từ model/metadata | VS1-A |
| `STATIC_ANALYSIS` | Từ compiler output (map, size, .su) | B1 |
| `MEASURED` | Từ execution trên phần cứng thật | B2 |
| `SIMULATED` | Từ fake/emulated device | Không bao giờ báo MEASURED |

**Không bao giờ** chuyển đổi hay promote một label thành label khác.

## 2. Timing methodology

### DWT cycle counter

- Kiểm tra `NOCYCCNT` bit trong `DWT_CTRL`.
- Enable `TRCENA` trong `DEMCR`.
- Nếu không available → `UNKNOWN`, không đoán.

### Đo per stage

| Stage | Cách đo |
|---|---|
| DSP | `tinyml_dsp_extract_channel` riêng |
| Model | `tinyml_predict_from_features` (VS1-B 5.2) |
| Total | `tinyml_pipeline_run` |

### Method

1. Warm-up runs.
2. Ít nhất **100 timed repeats** mỗi vector.
3. Report **min / median / p95 / max / stddev** theo **cycles**.
4. Đo empty-region overhead; show raw và overhead-corrected.
5. Ghi rõ interrupts enabled hay không.
6. Ghi flash wait states và cache/flash accelerator state.

## 3. Clock honesty

**Cycles là metric chính.** Milliseconds chỉ report khi clock được verify độc lập:

- So cycles qua long run với host wall-clock trong tolerance documented, **hoặc**
- So với hardware timer.

Nếu không verify được → latency theo đơn vị thời gian là `UNKNOWN`.

## 4. Conditions

Mỗi condition là một record riêng:

| Condition | Ghi chú |
|---|---|
| Default boot clock (HSI 16 MHz) | Mặc định |
| Full-speed PLL (168 MHz) | Nếu implement |

**Không mix** hai condition trong cùng một bảng.

## 5. Statistics

```python
min, median, p95, max, stddev  # tất cả theo cycles
```

Overhead correction:

```
corrected = raw - empty_region_overhead
```

## 6. On-target parity

So sánh cho mỗi embedded vector:

| So sánh | Metric |
|---|---|
| MCU class vs host-C class vs sklearn class | Agreement rate |
| MCU scores vs host-C scores | Max absolute difference |
| MCU features vs host-C features | Per-feature tolerance |

**Gate:** 100% class agreement, hoặc mọi mismatch giải thích được là boundary case
(margin < epsilon documented). Mismatch không giải thích được → FAIL.

Kỳ vọng float khác nhỏ: FPU có thể dùng FMA, math library khác host. Ghi rõ
floating-point contraction setting của compiler như một condition.

## 7. Stack và RAM

| Metric | Nguồn |
|---|---|
| Stack high-water mark | **MEASURED** (stack painting) — chỉ số RAM duy nhất MEASURED |
| `.data` / `.bss` | STATIC_ANALYSIS (map file) |

Stack **không bao giờ** trộn vào static RAM.

## 8. Persistence

| Bảng | Nội dung |
|---|---|
| `build_records` | variant, flags, hashes, toolchain, logs |
| `device_sessions` | board, IDCODE, UID hash, probe, channel, firmware hash |
| `hardware_observations` | register values, linked to session |
| `benchmark_runs` | condition JSON + hash, variant, session |
| `benchmark_measurements` | metric, stage, value, unit, evidence kind |

**Enforcement:** `MEASURED` row bị reject trừ khi reference device session có
`identity_verified=True`.
