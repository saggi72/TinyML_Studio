# ADP-M03 — IMPLEMENTATION REPORT

**Ngày:** 2026-12-09
**Milestone:** ADP-M03 — Runtime Adapter Framework
**Trạng thái:** COMPLETED · Evidence level: **INTEGRATION_TESTED**

---

## A. Step 0 Baseline (thực đo)

| Hạng mục | Giá trị thực tế |
|---|---|
| Full suite | **479 passed, 1 skipped, 0 failed** (40.26s) |
| So với báo cáo (479/1/88%) | **Khớp chính xác** |
| Ruff | All checks passed |
| MyPy | Không cài (NOT_APPLICABLE) |
| Schema version | **4** — đúng |
| Coverage baseline | 88% |

**Stop condition:** không xảy ra — baseline xanh, mọi thành phần ADP-M02/ADP-M01 cần thiết đều tồn tại.

## B. Documentation Inconsistencies Found

| # | Vấn đề | Thực tế kiểm tra |
|---|---|---|
| 1 | **Phase 02 M05** — prompt trước nói user xác nhận M05 hoàn thành | **KHÔNG tồn tại.** `src/tinyml/infrastructure/importing/` chỉ có `format_detector.py`, `staging.py`, `test_reader.py`. Không có thư mục `readers/`. Khớp với PROJECT_OVERVIEW (M05 NOT_IMPLEMENTED). |
| 2 | **Test count sum** — per-milestone cộng lại 484 vs tổng 480 | Đếm thực tế từ `--collect-only`: 479 passed + 1 skipped = 480. Chênh lệch do đếm chồng giữa milestone (một số test phục vụ nhiều milestone). |
| 3 | **Hardware tables** — báo cáo ADP-M01 nói 5 bảng | **Đúng:** `hw_architectures`, `hw_families`, `hw_chips`, `hw_boards`, `hw_targets`. |
| 4 | **`docs/project/`** — PROJECT_STATUS_AND_ROADMAP, IMPLEMENTATION_STATUS_MATRIX, ADR, TECHNICAL_DEBT_REGISTER | **KHÔNG tồn tại.** Không tạo trong task này (theo yêu cầu). |

## C. Files Created / Modified

### Created

```
src/tinyml/domain/runtime/
    __init__.py, descriptor.py, status.py, adapter.py,
    compatibility.py, registry.py
src/tinyml/application/runtime/
    __init__.py, compatibility_evaluator.py, runtime_service.py
src/tinyml/adapters/runtime/
    __init__.py, detection.py, tflite_micro.py, native_c.py
src/tinyml/infrastructure/repositories/runtime_repository.py
tests/unit/test_runtime_descriptor.py
tests/unit/test_compatibility_aggregation.py
tests/unit/test_compatibility_checks.py
tests/unit/test_runtime_detection.py
tests/integration/test_runtime_framework.py
tests/integration/test_runtime_migration.py
docs/adp_m03/README.md
docs/adp_m03/RUNTIME_DESCRIPTOR_SCHEMA.md
```

### Modified

```
src/tinyml/core/exceptions.py          + RuntimeErrorBase
src/tinyml/core/events/event_types.py  + 4 runtime events
src/tinyml/core/bootstrap.py           + RuntimeService, registry, evaluator, repository
src/tinyml/infrastructure/database/models.py       + 4 runtime tables
src/tinyml/infrastructure/database/migrations.py   + migration 5
tests/architecture/test_layers.py      + 3 runtime architecture tests
docs/PROJECT_OVERVIEW.md               section 3 updated with verified results
```

## D. Architecture Summary

| Layer | Nội dung |
|---|---|
| **Domain** | `RuntimeAdapter` port, `RuntimeDescriptor`, `CompatibilityRequest/Report`, `aggregate_status()`, `RuntimeAdapterRegistry` — không phụ thuộc infra/adapters/GUI |
| **Application** | `CompatibilityEvaluator` (9 checks), `RuntimeService` (public API) |
| **Adapters** | `TfliteMicroAdapter`, `NativeCAdapter`, detection helpers |
| **Infrastructure** | `SqliteRuntimeRepository`, migration 5 |

## E. Reused Components

| Component | Module path |
|---|---|
| Inspector framework | `tinyml.domain.model_artifact.inspector.ModelInspectorRegistry` |
| Model artifact/version | `tinyml.domain.model_artifact.artifact` |
| Deployment contract | `tinyml.domain.model_artifact.deployment_contract` |
| Target profile + capabilities | `tinyml.domain.hardware.hierarchy`, `tinyml.domain.hardware.resolver` |
| CapabilityService | `tinyml.application.hardware.capability_service` |
| Event Bus | `tinyml.core.events.event_bus` |
| Migration runner + backup | `tinyml.infrastructure.database.migrations` |
| Adapter registry pattern | `tinyml.domain.importing.registry` (M04) |
| VerificationStatus | `tinyml.domain.hardware.profile` |

## F. Test Results (thực đo sau implementation)

| Suite | Passed | Failed | Skipped |
|---|---:|---:|---:|
| ADP-M03 (6 file) | **106** | 0 | 0 |
| Full regression | **588** | 0 | 1 (POSIX-only) |

**Coverage ADP-M03 packages:** 69–100% (trung bình ~90%, đạt gate ≥85%).
**Total coverage:** 88% (không giảm so với baseline).
**Ruff:** All checks passed.
**Architecture tests:** 7/7 pass (3 test mới cho runtime).

Test tăng: 479 → 588 (+109).

## G. Defects Found

| ID | Severity | Mô tả | Trạng thái |
|---|---|---|---|
| M03-D01 | **HIGH** | `_check_storage_mode` crash với `ValueError` khi contract dùng storage mode không map được sang enum runtime (SD_CARD) | **FIXED** — trả `UNSUPPORTED` với reason rõ ràng |
| M03-D02 | **HIGH** | `CompatibilityReport.from_dict` không lưu `model_id`/`model_version`/`artifact_format` → đọc lại từ DB tạo ref rỗng, crash | **FIXED** — `to_dict` lưu đủ trường |
| M03-D03 | MEDIUM | Architecture test ban đầu flag lazy `import onnx` bên trong hàm như module-level | **FIXED** — test chỉ kiểm tra top-level imports |

## H. Known Limitations & Technical Debt

| Hạng mục | Trạng thái |
|---|---|
| Runtime ranking / automatic selection | NOT_IMPLEMENTED (ADP-M04) |
| Model conversion | NOT_IMPLEMENTED (trả `NOT_IMPLEMENTED`) |
| Integration code generation | NOT_IMPLEMENTED (trả `NOT_IMPLEMENTED`) |
| Resource estimation thật | NOT_IMPLEMENTED (trả `NOT_IMPLEMENTED`) |
| TFLite Micro operator table | UNKNOWN — không có nguồn chính thức kèm version |
| Vendor runtimes (X-CUBE-AI, ESP-DL) | Chưa implement — future adapters |
| Detection as Task Manager job | Chạy đồng bộ (operations ngắn); cancellation chưa cần |
| `PARTIALLY_SUPPORTED` status | Enum có nhưng chưa dùng trong aggregation |

## I. Milestone Status

# ADP-M03 COMPLETED

**Evidence level: INTEGRATION_TESTED**

Đạt được:
- IMPLEMENTED ✔
- UNIT_TESTED ✔
- INTEGRATION_TESTED ✔
- BUILD_VERIFIED ✘ (không có firmware build)
- HARDWARE_VERIFIED ✘ (không có phần cứng thật)

**Acceptance criteria:** tất cả 11 mục đạt.

## J. Recommended Next Step

**ADP-M04 — Automatic Runtime Selection**

ADP-M04 có thể dùng trực tiếp:
- `CompatibilityReport` (overall_status + per-check results) làm input cho ranking.
- `RuntimeService.list_reports()` để lấy lịch sử đánh giá.
- `RuntimeDescriptor` để so sánh capability giữa các runtime.
- `CapabilityService` (ADP-M01) để đánh giá target constraints.

Không có blocker. Không triển khai ADP-M04 trong milestone này.
