# ADP-M01 — CAPABILITY MODEL

**Date:** 2026-12-09

---

## 1. Principles

1. Capabilities are declarative data, never chip-name conditionals.
2. Unknown is not unsupported: `None` resolves to `UNKNOWN`, not `NOT_SUPPORTED`.
3. Not verified is not compatible: `NOT_VERIFIED` never becomes `SUPPORTED`.
4. RAM/flash are never summed across hierarchy levels.
5. Board may restrict chip capabilities but never add unsupported ones.
6. Conflicts are reported, never silently resolved.

## 2. Resolution Order

```
Architecture → Family → Chip → Board → Effective Target
```

| Level | Provides |
|---|---|
| Architecture | architecture, instruction_set, word_size_bits |
| Family | grouping only (no capability values in ADP-M01) |
| Chip | CPU, memory, interfaces, execution/storage modes, toolchains, runtimes |
| Board | memory restrictions, exposed interfaces, execution/storage restrictions |

## 3. Resolved Value

Every capability resolves to:

| Field | Meaning |
|---|---|
| `resolved_value` | The effective value (`None` when unknown) |
| `source_level` | ARCHITECTURE / FAMILY / CHIP / BOARD / TARGET / NONE |
| `source_profile_id` | Which profile supplied the value |
| `verification_status` | VERIFIED / PARTIALLY_VERIFIED / NOT_VERIFIED / UNKNOWN / CONFLICT |
| `resolution_status` | RESOLVED / UNKNOWN / CONFLICT / NOT_SUPPORTED / NOT_VERIFIED |
| `warnings` | Non-fatal notes (e.g. board override) |
| `conflicts` | Conflict descriptions |

## 4. Conflict Rules

| Situation | Result |
|---|---|
| Board RAM/flash > chip value | `CONFLICT`, chip value kept |
| Board declares interface the chip lacks | `CONFLICT` recorded |
| Chip instruction set ≠ architecture | `CONFLICT` recorded |
| Board restricts execution/storage modes | `RESOLVED` with warning |
| Board exposes subset of chip interfaces | `RESOLVED` with warning |

## 5. Explainability

`CapabilityResolver.explain_capability(report, name)` returns a single line with the value,
source level, source profile, verification status, resolution status, warnings and
conflicts.

## 6. Verification Status

| Status | Meaning |
|---|---|
| `VERIFIED` | Backed by evidence (datasheet/reference manual) |
| `PARTIALLY_VERIFIED` | Some fields verified, others unknown |
| `NOT_VERIFIED` | No verification performed |
| `UNKNOWN` | Value not known |
| `CONFLICT` | Sources disagree |

Evidence entries record source_type, source_name, URL/document reference, document
version, page/section, verifier, timestamp and notes.

## 7. Reference Profile Honesty

STM32F407VG and ESP32-S3 profiles are `PARTIALLY_VERIFIED`:

- Nominal RAM/flash only; application budgets left `null`.
- FPU/DSP/PSRAM left `null` where not verified.
- Runtime compatibility left empty (`NOT_VERIFIED`).
- FreeRTOS listed only where the vendor SDK ships it (ESP-IDF); STM32 FreeRTOS support is
  not claimed.
- `last_verified_at` is `null` — no hardware verification was performed.
