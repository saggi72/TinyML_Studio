# ADP-M01 — TARGET PROFILE ARCHITECTURE

**Date:** 2026-12-09
**Scope:** Target Profile & Capability System
**Status:** Implemented and tested

---

## 1. Overview

ADP-M01 adds a versioned hardware hierarchy on top of the Phase 01 flat `HardwareProfile`:

```
ArchitectureProfile → FamilyProfile → ChipProfile → BoardProfile
                                              ↓
                                    CapabilityResolver
                                              ↓
                                    TargetProfile (effective)
```

The flat `HardwareProfile` remains for backward compatibility; it is not replaced.

## 2. Layers

| Layer | Files | Responsibility |
|---|---|---|
| Domain | `domain/hardware/{capabilities,evidence,hierarchy,resolver,validation,hierarchy_repository}.py` | Models, resolver, validation, repository ABC |
| Application | `application/hardware/{target_profile_manager,capability_service}.py` | CRUD, validation, capability queries |
| Infrastructure | `infrastructure/repositories/hardware_repository.py`, migration 3 | SQLite persistence |

Domain has no PyQt6, SQLAlchemy or GUI dependency.

## 3. Domain Model

| Entity | Key fields |
|---|---|
| `ArchitectureProfile` | architecture_id, name, instruction_set, word_size_bits, endianness, address_space_bits, supported_abi |
| `FamilyProfile` | family_id, name, architecture_id, parent_family_id (single level) |
| `ChipProfile` | chip_id, manufacturer, family_id, architecture_id, part_number, cpu, memory, peripheral/toolchain/runtime capabilities, execution/storage modes, communication interfaces |
| `BoardProfile` | board_id, manufacturer, name, chip_id, board_revision, memory, peripherals, communication/debug/programming interfaces, power_constraints |
| `TargetProfile` | target_id, name, target_type, references, effective_capabilities, effective_resources, supported modes/toolchains/runtimes, profile_version |

All profiles carry `schema_version`, `verification_status`, `source`, `evidence`,
`created_at`, `updated_at`.

## 4. Capability Metadata

| Type | Contents |
|---|---|
| `CpuCapabilities` | architecture, instruction_set, word_size_bits, frequency_hz, core_count, fpu, dsp, simd, cache_bytes, accelerator |
| `MemoryCapabilities` | internal/external RAM/flash, reserved, application budgets, memory_type/bus/alignment, access_constraints |
| `RuntimeCapability` | runtime_id, supported architectures/formats/operators/dtypes/quantization/execution modes, memory & toolchain requirements |
| `ToolchainCapability` | compiler_id, family, architectures, languages, standards, ABI, optimization levels, linker/debug support, version constraints |

Enums: `ExecutionMode` (BARE_METAL, FREERTOS), `StorageMode` (EMBEDDED_MODEL,
INTERNAL_FLASH, EXTERNAL_FLASH, SD_CARD, FILESYSTEM, OTHER), `CommunicationInterface`
(UART, SPI, I2C, CAN, USB, ETHERNET, WIFI, BLUETOOTH, OTHER).

## 5. Persistence

Migration 3 creates `hw_architectures`, `hw_families`, `hw_chips`, `hw_boards`,
`hw_targets`. Each row stores indexed identity columns plus a full JSON payload, so the
domain model can evolve without schema churn. Existing tables are untouched; the upgrade
is idempotent and backs up the database file first.

## 6. Public API

| Service | Methods |
|---|---|
| `TargetProfileManager` | create_profile, update_profile, delete_profile, get_profile, list_profiles, validate_profile, import_profile, export_profile |
| `CapabilityService` | get_capabilities, check_execution_mode, check_storage_mode, check_toolchain_support, check_runtime_metadata, compare_targets |
| `CapabilityResolver` | resolve_target, explain_capability |
| `TargetProfileValidator` | validate_architecture, validate_family, validate_chip, validate_board, validate_target |

## 7. Events

`target.profile.created`, `target.profile.updated`, `target.profile.deleted`,
`target.profile.validated`, `target.profile.imported`, `target.capability.resolved`.

## 8. Known Limitations

- No runtime adapter implementation (ADP-M03).
- No model artifact management (ADP-M02).
- No automatic runtime selection.
- Family inheritance is single-level (parent link only).
- No hardware verification performed — reference profiles are `PARTIALLY_VERIFIED` at most.
