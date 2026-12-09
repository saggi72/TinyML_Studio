# ADP-M01 — Target Profile & Capability System

Tài liệu của ADP-M01: hệ thống phân cấp phần cứng và capability.

## Cấu trúc

| File | Nội dung |
|---|---|
| `architecture/adp_m01_repository_audit.md` | Audit repository + quyết định reuse/extend |
| `architecture/adp_m01_target_profile_architecture.md` | Kiến trúc hierarchy + persistence + API |
| `architecture/adp_m01_capability_model.md` | Capability model, resolution rules, conflicts |
| `guides/target_profile_schema.md` | Schema YAML cho 5 cấp profile |
| `guides/target_profile_import_export.md` | Import/export + resolve + query |
| `validation/adp_m01_validation_report.md` | Kết quả kiểm định + defect |

## Nội dung chính

- Hierarchy: `ArchitectureProfile → FamilyProfile → ChipProfile → BoardProfile → TargetProfile`
- `CapabilityResolver` với provenance, conflict detection, `explain_capability()`
- Migration 3: 5 bảng `hw_*`
- Reference profiles: STM32F407VG/Discovery, ESP32-S3/DevKitC-1 (PARTIALLY_VERIFIED)

## Kết quả

- 74 tests mới, full suite 368 pass, coverage 87%, ruff sạch.
- Trạng thái: **READY WITH CONDITIONS** (chưa HARDWARE_VERIFIED).
