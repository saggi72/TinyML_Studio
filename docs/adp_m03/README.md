# ADP-M03 — Runtime Adapter Framework

Tài liệu của ADP-M03: runtime adapter contracts, descriptors, installation detection và
per-runtime compatibility evaluation.

## Cấu trúc

| File | Nội dung |
|---|---|
| `README.md` | Mục đích, kiến trúc, interfaces, status enums, aggregation rules, cách thêm adapter |
| `RUNTIME_DESCRIPTOR_SCHEMA.md` | Field reference đầy đủ + ví dụ |

## Nội dung chính

- **RuntimeAdapter port** — descriptor, detect_installation, inspect_model (delegate ADP-M02),
  evaluate_compatibility, estimate_resources, runtime_config_schema, convert/integration_code_spec
  (NOT_IMPLEMENTED).
- **RuntimeDescriptor** — mọi claim có `source` + `verification_state`; unknown keys bị reject.
- **RuntimeAdapterRegistry** — DI, không global, duplicate id bị reject.
- **Installation detection** — `importlib.util.find_spec` cho Python package (không import),
  subprocess `shell=False` + timeout cho external tool.
- **CompatibilityEvaluator** — 9 bước kiểm tra, aggregation rules, content hash deterministic.
- **Reference adapters** — TFLite Micro, Native C (cả hai trung thực về operator coverage).
- **Persistence** — migration v5, 4 bảng, report immutable.

## Aggregation Rules

| Rule | Kết quả |
|---|---|
| Bất kỳ required check `UNSUPPORTED`/`DEPENDENCY_MISSING`/`NOT_IMPLEMENTED` | `UNSUPPORTED` |
| Không `UNSUPPORTED` nhưng có `UNKNOWN` | `UNKNOWN` |
| Không `UNSUPPORTED`/`UNKNOWN` nhưng có `NOT_VERIFIED` | `NOT_VERIFIED` |
| Tất cả required check `SUPPORTED` | `SUPPORTED` |

Unknown không bao giờ được nâng thành SUPPORTED.

### ADP-M03.1 — Corrected aggregation (2026-12-09)

Precedence-based aggregation. Overall status = highest-precedence status among required checks:

```
UNSUPPORTED > NOT_IMPLEMENTED > DEPENDENCY_MISSING > UNKNOWN > NOT_VERIFIED > SUPPORTED
```

Ba tình huống khác nhau được giữ tách biệt:

| Status | Ý nghĩa |
|---|---|
| `UNSUPPORTED` | Runtime không làm được |
| `NOT_IMPLEMENTED` | TinyML Studio chưa xây tính năng đó |
| `DEPENDENCY_MISSING` | Tool chưa cài trên máy này |

**Installation check là informational** — không tham gia aggregation. Runtime chưa cài vẫn
được đánh giá từ descriptor; report hiển thị installation status riêng.

**Change history:**

| Version | Thay đổi |
|---|---|
| adp-m03 | Ban đầu: UNSUPPORTED/DEPENDENCY_MISSING/NOT_IMPLEMENTED đều gộp thành UNSUPPORTED |
| **adp-m03.1** | Precedence-based; installation informational; TFLM descriptor chỉ giữ claim có nguồn |

Report cũ giữ `generator_version` (`adp-m03`) và vẫn đọc được; không bao giờ bị ghi đè.

## Kết quả

- 109 tests mới, full suite **588 pass**, 1 skipped (POSIX-only), coverage 88%, ruff sạch.
- Trạng thái: **COMPLETED** · Evidence level: **INTEGRATION_TESTED**.
- Không claim `BUILD_VERIFIED` hay `HARDWARE_VERIFIED`.

### ADP-M03.1 corrections

- **C1** — aggregation precedence; installation informational; generator version `adp-m03.1`.
- **C2** — coverage: `native_c.py` 69%→100%, `tflite_micro.py` 73%→97%,
  `runtime_repository.py` 82%→92%. Tất cả module ADP-M03 ≥ 89%.
- **C3** — TFLM descriptor: bỏ FLOAT16/INT16/UINT8 quantization, EXTERNAL_MODEL, FREERTOS,
  architecture list (không có nguồn kèm version).
- **C4** — accepted debt: `PARTIALLY_SUPPORTED` chưa dùng trong aggregation; detection chạy đồng bộ.
