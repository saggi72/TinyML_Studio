# ADP-M01 — VALIDATION REPORT

**Date:** 2026-12-09
**Scope:** Target Profile & Capability System

---

## 1. Test Results

| Suite | File | Count | Result |
|---|---|---|---|
| Hierarchy domain | `tests/unit/test_hardware_hierarchy.py` | 22 | PASS |
| Capability resolver | `tests/unit/test_capability_resolver.py` | 12 | PASS |
| Validation | `tests/unit/test_hardware_validation.py` | 13 | PASS |
| Repository (SQLite) | `tests/integration/test_hardware_repository.py` | 12 | PASS |
| Services + reference profiles | `tests/integration/test_target_profile_services.py` | 15 | PASS |
| **ADP-M01 total** | | **74** | **PASS** |

## 2. Full Suite

```
pytest -q                      -> 368 passed, 1 skipped in 24.22s
pytest --cov=tinyml            -> 87% (4739 statements)
ruff check src tests           -> All checks passed
pytest tests/architecture -q   -> 4 passed
```

The single skip is a POSIX-only permission test (`NOT_APPLICABLE` on Windows).

## 3. Regression

Phase 01 (128), M01–M03 (92) and M04 (78) tests all still pass. Test count: 298 → 368
(+70 net; 74 new ADP-M01 tests, 4 legacy tests adjusted for the new profile directory).

## 4. Quality Gates

| Gate | Result |
|---|---|
| No CRITICAL/HIGH defects | PASS |
| Phase 01 not broken | PASS |
| No duplicate Hardware Target Profile Foundation | PASS (flat profile kept, hierarchy added) |
| No circular dependency | PASS (architecture test) |
| No SQL in Domain Layer | PASS |
| No GUI dependency in Domain/Application | PASS (architecture test) |
| No hardcoded chip-name compatibility logic | PASS (capability-based resolver) |
| No fabricated hardware specifications | PASS (unknowns stay null; see §6) |
| Schema version managed | PASS (migration 3, profile schema_version) |
| Migration safe | PASS (idempotent, backup, no drops) |
| Unit / integration / regression tests | PASS |
| Ruff | PASS |
| MyPy | NOT_APPLICABLE (not configured in repository) |

## 5. Evidence Levels

| Level | Status |
|---|---|
| IMPLEMENTED | PASS |
| UNIT_TESTED | PASS |
| INTEGRATION_TESTED | PASS |
| BUILD_VERIFIED | NOT_APPLICABLE (no firmware build in ADP-M01) |
| HARDWARE_VERIFIED | **NOT_VERIFIED** — no physical hardware was used |

## 6. Reference Profile Verification

| Profile | Verification | Notes |
|---|---|---|
| STM32F407VG chip | PARTIALLY_VERIFIED | DS8626 Rev 12: 192 KB SRAM, 1 MB Flash, 168 MHz, FPU, DSP |
| STM32F407 Discovery board | PARTIALLY_VERIFIED | UM1472: interfaces exposed, no Ethernet PHY |
| ESP32-S3 chip | PARTIALLY_VERIFIED | Datasheet v1.5: dual-core LX7 240 MHz, 512 KB SRAM |
| ESP32-S3-DevKitC-1 board | PARTIALLY_VERIFIED | User guide v1.1 |

Deliberately left unknown: application RAM/flash budgets, FPU/DSP/PSRAM on ESP32-S3,
runtime compatibility, FreeRTOS on STM32, `last_verified_at`.

## 7. Defects Found and Fixed

| ID | Severity | Description | Status |
|---|---|---|---|
| ADP01-D01 | HIGH | ESP32-S3 `internal_ram_bytes` was written as 536870912 (512 MB) instead of 524288 (512 KB) | **FIXED** before commit |
| ADP01-D02 | MEDIUM | `from_dict` required `created_at`/`updated_at`, so hand-written profile files failed to import | **FIXED** — timestamps optional, generated on import |
| ADP01-D03 | MEDIUM | Hierarchy profiles in `profiles/mcu/` broke the legacy flat loader | **FIXED** — moved to `profiles/mcu/hierarchy/` |

## 8. Limitations

- No hardware verification performed.
- Family inheritance is single-level.
- No runtime adapter, model artifact management or automatic runtime selection.
- No GUI for target profiles (later milestone).
