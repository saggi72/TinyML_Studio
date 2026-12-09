# ADP-M01 — REPOSITORY AUDIT (Target Profile & Capability System)

**Date:** 2026-12-09
**Scope:** ADP-M01 Target Profile & Capability System
**Status:** Audit complete — implementation proceeds per the decisions below

---

## 1. Existing Implementation

| Component | Location | State |
|---|---|---|
| `HardwareProfile` (flat) | `domain/hardware/profile.py` | Phase 01 foundation: single flat profile (target_id, manufacturer, board_name, chip_name, category, architecture, ram/flash, compiler, runtime, capability lists) |
| `HardwareCategory` | same | `MCU`, `EMBEDDED_LINUX`, `EDGE_AI`, `INDUSTRIAL_PC` |
| `VerificationStatus` | same | `VERIFIED`, `NOT_VERIFIED`, `UNKNOWN` |
| `SourceInformation` | same | `source`, `reference` |
| `HardwareProfileRegistry` | `domain/hardware/registry.py` | In-memory registry keyed by `target_id` |
| `HardwareProfileLoader` | `adapters/hardware/profile_loader.py` | YAML/JSON loader |
| `HardwareService` | `application/hardware/hardware_service.py` | Load/register/list/get profiles |
| Sample profiles | `profiles/mcu/*.yaml` | 3 samples, all `NOT_VERIFIED`, null specs |
| Migration runner | `infrastructure/database/migrations.py` | Versions 1 (Phase 01), 2 (datasets) |
| `Database` | `infrastructure/database/database.py` | SQLite + SQLAlchemy, FK pragma, sessions |
| Event Bus / Task Manager / ServiceRegistry | `core/` | Reusable |
| Validation conventions | `domain/workflow/validation.py`, `domain/importing/*` | Structured issues, domain errors |

## 2. Existing Public APIs

- `HardwareService.load_profile(path)`, `load_directory(dir)`, `list_profiles(category)`, `get_profile(target_id)`
- `HardwareProfileRegistry.register/get/try_get/list_profiles`
- `HardwareProfile.to_dict()/from_dict()`
- Registered in bootstrap: `HardwareProfileRegistry`, `HardwareService`

## 3. Existing Database Schema

| Version | Tables |
|---|---|
| 1 | `app_metadata`, `tasks` |
| 2 | `datasets`, `dataset_versions` |

No hardware tables exist yet. Hardware profiles are file-based only.

## 4. Existing Dependencies

PyQt6, pydantic, PyYAML, SQLAlchemy, networkx (runtime); pytest, pytest-qt, pytest-cov, ruff (dev).

## 5. Reusable Components

| Component | Decision |
|---|---|
| `VerificationStatus` | **Extend** — add `PARTIALLY_VERIFIED`, `CONFLICT` (existing values unchanged) |
| `SourceInformation` | **Extend** — keep fields, add evidence list on profiles |
| `HardwareCategory` | **Reuse** as-is |
| `HardwareProfile` (flat) | **Reuse unchanged** — legacy flat profile stays loadable (backward compatibility) |
| `HardwareProfileRegistry` | **Reuse unchanged** — legacy registry stays |
| `HardwareService` | **Reuse unchanged** — legacy service stays |
| Migration runner | **Extend** — add migration 3 (hardware hierarchy tables) |
| `Database` | **Reuse** — no second manager |
| Event Bus | **Reuse** — add `target.*` event types |
| Task Manager | **Reuse** — not needed for ADP-M01 (operations are synchronous) |
| `ServiceRegistry` / bootstrap | **Reuse** — register new services |
| Validation conventions | **Follow** — structured issues with codes/severity |

## 6. Missing Components (to create)

| Component | Layer |
|---|---|
| `Evidence` metadata | Domain |
| `ArchitectureProfile`, `FamilyProfile`, `ChipProfile`, `BoardProfile`, `TargetProfile` | Domain |
| Capability metadata (`CpuCapabilities`, `MemoryCapabilities`, `RuntimeCapability`, `ToolchainCapability`, enums) | Domain |
| `CapabilityResolver` + `ResolvedValue` | Domain |
| Structured validation (`ValidationIssue`, `Severity`) | Domain |
| `HardwareHierarchyRepository` ABC | Domain |
| `SqliteHardwareRepository` | Infrastructure |
| Migration 3 | Infrastructure |
| `TargetProfileManager`, `CapabilityService`, `TargetProfileValidator` | Application |
| STM32 / ESP32 reference profiles | `profiles/mcu/` |

## 7. Potential Breaking Changes

| Risk | Mitigation |
|---|---|
| Extending `VerificationStatus` enum | Additive only; existing values unchanged |
| Migration 3 on existing databases | Idempotent `checkfirst=True`, backup before upgrade, no table drops |
| New services in bootstrap | Additive registration; existing keys untouched |
| `HardwareProfile` untouched | Legacy loader/service/registry tests keep passing |

## 8. Proposed Extension Architecture

```
ArchitectureProfile → FamilyProfile → ChipProfile → BoardProfile
                                              ↓
                                    CapabilityResolver
                                              ↓
                                       TargetProfile (effective)
```

- Domain: hierarchy models, capability metadata, resolver, validation, repository ABC.
- Infrastructure: SQLite repository + migration 3.
- Application: manager, capability service, validator.
- Legacy flat `HardwareProfile` remains for Phase 01 compatibility.

## 9. Files Expected to Change

`core/exceptions.py` (+`HardwareHierarchyError`), `core/events/event_types.py` (+`target.*`),
`infrastructure/database/models.py` (+5 tables), `infrastructure/database/migrations.py`
(+migration 3), `infrastructure/repositories/__init__.py`, `domain/hardware/__init__.py`,
`core/bootstrap.py`.

## 10. Files That Must Remain Untouched

`domain/hardware/profile.py` (except the additive enum extension), `domain/hardware/registry.py`,
`adapters/hardware/profile_loader.py`, `application/hardware/hardware_service.py`,
`profiles/mcu/*_sample.yaml`, all Phase 01 / M01–M04 tests.

## 11. Decision Table

| Thành phần | Quyết định |
|---|---|
| Existing Hardware Target Profile | **Reuse** (flat profile) + **Extend** (new hierarchy alongside) |
| Existing Repository | **Reuse** (project/dataset repos untouched) + **Extend** (new hardware repo) |
| Existing Database | **Reuse** |
| Existing Event Bus | **Reuse** |
| Existing Task Manager | **Reuse** (not required this milestone) |
| Existing Validation | **Reuse conventions** + **Extend** (structured issues) |
| New components | Only the hierarchy, resolver, validation, repository, services listed in §6 |

No second TargetProfile system is created: the flat `HardwareProfile` is the legacy
Phase 01 representation; the hierarchy is the ADP-M01 representation, and both coexist.
