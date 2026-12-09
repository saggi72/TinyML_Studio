# Build Profile Schema (VS1-B)

**Version:** 1 · schema_version = 1

---

## 1. Ví dụ đầy đủ

```yaml
schema_version: 1
profile_id: stm32f407-discovery
target_profile_id: stm32f407-discovery-target

cpu_flags:
  mcpu:
    value: cortex-m4
    source: ST DS8626 Rev 12
    verification_state: VERIFIED
    origin: PROFILE
  mthumb:
    value: ""
    source: ST DS8626 Rev 12
    verification_state: VERIFIED
    origin: PROFILE
  mfloat_abi:
    value: hard
    source: ST DS8626 Rev 12
    verification_state: VERIFIED
    origin: PROFILE
  mfpu:
    value: fpv4-sp-d16
    source: ST DS8626 Rev 12
    verification_state: VERIFIED
    origin: PROFILE

defines:
  - STM32F407xx
  - USE_HAL_DRIVER

memory_regions:
  - name: FLASH
    origin: 0x08000000
    length: 1048576
    source: ST DS8626 Rev 12
    verification_state: VERIFIED
  - name: RAM
    origin: 0x20000000
    length: 131072
    source: ST DS8626 Rev 12
    verification_state: VERIFIED

clock_options:
  sysclk_hz:
    value: "16000000"
    source: ST RM0090 (HSI default)
    verification_state: VERIFIED
    origin: PROFILE

compiler_warnings:
  - -Wall
  - -Wextra
  - -Werror
  - -Wdouble-promotion
  - -Wfloat-conversion

source: ST DS8626 Rev 12 / RM0090 Rev 20
verification_state: PARTIALLY_VERIFIED
```

## 2. Field reference

| Field | Type | Bắt buộc | Ghi chú |
|---|---|---|---|
| `schema_version` | int | — | Mặc định 1 |
| `profile_id` | str | ✔ | Unique |
| `target_profile_id` | str | ✔ | Link tới ADP-M01 target |
| `cpu_flags` | dict[str, BuildValue] | — | `-mcpu`, `-mthumb`, `-mfloat-abi`, `-mfpu` |
| `defines` | list[str] | — | Preprocessor defines |
| `memory_regions` | list[MemoryRegion] | — | Từ linker script |
| `clock_options` | dict[str, BuildValue] | — | Clock configuration |
| `compiler_warnings` | list[str] | — | Mặc định 5 warnings nghiêm ngặt |
| `source` | str | — | Provenance |
| `verification_state` | enum | — | VERIFIED / PARTIALLY_VERIFIED / NOT_VERIFIED / UNKNOWN |

## 3. BuildValue

| Field | Ý nghĩa |
|---|---|
| `value` | Giá trị thực (`null` = UNKNOWN) |
| `source` | Nguồn |
| `verification_state` | Trạng thái xác minh |
| `origin` | `PROFILE` / `USER_DECLARED` / `UNKNOWN` |

## 4. Unknown value policy

- Giá trị `UNKNOWN` → build bị **refuse**.
- User có thể pass override → ghi là `USER_DECLARED`.
- Không bao giờ tự đoán giá trị.

## 5. Forbidden

| Flag | Lý do |
|---|---|
| `-ffast-math` | Phá float parity |

## 6. Validation

| Lỗi | Code |
|---|---|
| profile_id rỗng | `BUILD_PROFILE_INVALID` |
| target_profile_id rỗng | `BUILD_PROFILE_INVALID` |
| Schema version sai | `BUILD_PROFILE_SCHEMA_UNSUPPORTED` |
| `-ffast-math` | `BUILD_PROFILE_INVALID` |
| Unknown key | `BUILD_PROFILE_UNKNOWN_KEYS` |
| Unknown value không override | `BUILD_PROFILE_UNKNOWN_VALUE` |
| YAML parse lỗi | `BUILD_PROFILE_PARSE_ERROR` |
