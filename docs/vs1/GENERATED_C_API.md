# Generated C API

**Version:** VS1-A · generator version `vs1-a-1.0.0`

---

## 1. Files

| File | Nội dung |
|---|---|
| `tinyml_model.h` | Public API |
| `tinyml_model.c` | Pipeline: DSP → normalization → model → scores |
| `tinyml_model_data.c` | `const` arrays (model weights) — đặt trong flash |
| `tinyml_model_data.h` | Extern declarations |
| `tinyml_dsp.c` / `tinyml_dsp.h` | DSP feature library (C99) |

Mỗi file bắt đầu bằng header comment chứa generator version, artifact SHA-256, spec hash
và "DO NOT EDIT".

## 2. Public API

```c
int tinyml_pipeline_run(const float *window, size_t n_samples, size_t n_channels,
                        float *scores, size_t n_classes);

int tinyml_predict_from_features(const float *features, float *scores, size_t n_classes);

int tinyml_predict_class(const float *window, size_t n_samples, size_t n_channels);
```

`tinyml_predict_from_features` (VS1-B 5.2) chạy riêng model stage trên features đã
normalize, cho phép đo và test từng stage độc lập.

### Tham số

| Tham số | Ý nghĩa |
|---|---|
| `window` | Mảng phẳng `n_samples × n_channels` float32, channel-major |
| `n_samples` | Số mẫu mỗi channel |
| `n_channels` | Số channel (phải khớp spec) |
| `scores` | Output buffer `n_classes` float32 |
| `n_classes` | Số class (phải khớp model) |

### Return codes

| Code | Ý nghĩa |
|---|---|
| ≥ 0 | Class index dự đoán |
| -1 | Con trỏ NULL |
| -2 | Số channel không khớp |
| -3 | Số class không khớp |
| -4 | DSP extraction lỗi |

**Không bao giờ ghi ngoài bounds.**

## 3. DSP API

```c
int tinyml_dsp_extract_channel(const float *signal, size_t n_samples,
                               float sample_rate_hz,
                               const float *band_edges_hz,
                               float *out_features);

void tinyml_dsp_fft_real(const float *input, size_t n, float *out_re, float *out_im);
```

`out_features` phải có `TINYML_FEATURE_COUNT + TINYML_FFT_BAND_COUNT` (14) phần tử.

## 4. Ràng buộc

| Ràng buộc | Chi tiết |
|---|---|
| Ngôn ngữ | C99 |
| Kiểu số | float32 |
| Cấp phát | Không dynamic; static buffers sized at generation time |
| libc | Chỉ `<math.h>`, `<stdint.h>`, `<stddef.h>` |
| FFT | Radix-2 tự viết, portable |
| CMSIS-DSP | Chưa dùng (optimization sau này) |
| Cảnh báo | Compile sạch với `-Wall -Wextra -Werror` (gcc/clang) hoặc `/W4 /WX` (MSVC) |

**Verified compilers (VS1-A.1 F5):**
- `arm-none-eabi-gcc` 14.2.1 với `-std=c99 -Wall -Wextra -Werror -Wdouble-promotion -Wfloat-conversion` — **verified** cho cả 3 model families.
- MSVC — verified cho host parity DLL.

## 5. Cây model trong C

**Decision tree:** bảng dữ liệu + vòng lặp, không nested if-chain → code size dự đoán được.

**Random forest:** tất cả tree flatten vào mảng phẳng với `tinyml_tree_offsets[]` — không
cần bảng con trỏ.

## 6. Sanitization

Tên class được sanitize thành C identifier hợp lệ (`sanitize_identifier`):
- Ký tự không phải `[0-9a-zA-Z_]` → `_`
- Bắt đầu bằng số → thêm `_`
- Chuyển lowercase

## 7. Determinism

Cùng model JSON + spec + generator version → **byte-identical** C output.
Test `test_codegen_is_byte_identical` xác nhận điều này.

## 8. Tích hợp firmware

```c
#include "tinyml_model.h"

float window[N_SAMPLES * N_CHANNELS];  /* fill from sensor */
float scores[N_CLASSES];
int predicted = tinyml_pipeline_run(window, N_SAMPLES, N_CHANNELS, scores, N_CLASSES);
```

**Không có claim nào về hành vi trên MCU.** Folder này chỉ được verify trên host.
