# Phase 02 — Data Management & Import Engine

Tài liệu của Phase 02: dataset domain, repository, storage, import engine foundation.

## Cấu trúc

| File | Nội dung |
|---|---|
| `architecture/PHASE_02_M01_M03_AUDIT.md` | Audit M01–M03 |
| `architecture/PHASE_02_DATA_MODEL.md` | Dataset domain model (M01) |
| `architecture/PHASE_02_DATABASE_SCHEMA.md` | Schema + migration runner (M02) |
| `architecture/PHASE_02_STORAGE_ARCHITECTURE.md` | Dataset storage manager (M03) |
| `architecture/PHASE_02_M04_AUDIT.md` | Audit M04 import engine |
| `architecture/PHASE_02_M04_IMPORT_ENGINE.md` | Kiến trúc import engine |
| `architecture/PHASE_02_M04_ADAPTER_CONTRACT.md` | DataReader port + registry |
| `architecture/PHASE_02_M04_IMPORT_STATE_MACHINE.md` | State machine + cancellation |
| `architecture/PHASE_02_M04_RECOVERY_DESIGN.md` | Staging + recovery |
| `development/IMPORT_ENGINE_DEVELOPER_GUIDE.md` | Hướng dẫn phát triển reader |
| `reports/PHASE_02_M01_M03_REPORT.md` | Báo cáo M01–M03 |
| `reports/PHASE_02_M04_IMPLEMENTATION_REPORT.md` | Báo cáo M04 |

## Milestones

| Milestone | Nội dung | Trạng thái |
|---|---|---|
| M01 | Dataset Domain Model | COMPLETE |
| M02 | Dataset Repository + Migrations | COMPLETE |
| M03 | Dataset Storage Manager | COMPLETE |
| M04 | Import Engine Foundation | COMPLETE |

## Kết quả

- 298 tests pass (sau M04), coverage 85%, ruff sạch.
- Không có production format readers (M05).
