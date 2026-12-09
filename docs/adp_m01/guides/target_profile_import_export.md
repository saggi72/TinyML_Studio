# TARGET PROFILE IMPORT / EXPORT GUIDE

**Version:** ADP-M01

---

## 1. Export

```python
from pathlib import Path

manager.export_profile(chip_profile, Path("out/stm32f407vg_chip.yaml"))
manager.export_profile(chip_profile, Path("out/stm32f407vg_chip.json"))
```

The suffix selects the format: `.json` writes JSON, anything else writes YAML.

## 2. Import

```python
architecture = manager.import_profile("architecture", Path("profiles/mcu/hierarchy/stm32f407_architecture.yaml"))
family = manager.import_profile("family", Path("profiles/mcu/hierarchy/stm32f4_family.yaml"))
chip = manager.import_profile("chip", Path("profiles/mcu/hierarchy/stm32f407vg_chip.yaml"))
board = manager.import_profile("board", Path("profiles/mcu/hierarchy/stm32f407_discovery_board.yaml"))
```

Import validates the file structure, constructs the profile and persists it. A
`target.profile.imported` event is emitted.

## 3. Build and Persist a Target

```python
from tinyml.domain.hardware import build_target_from_hierarchy

target = build_target_from_hierarchy(
    "stm32f407-discovery-target",
    "STM32F407 Discovery",
    architecture,
    family,
    chip,
    board,
)
manager.create_profile(target)
```

## 4. Resolve Capabilities

```python
from tinyml.domain.hardware import CapabilityResolver

resolver = CapabilityResolver()
report = resolver.resolve_target(target, architecture, family, chip, board)

print(resolver.explain_capability(report, "frequency_hz"))
print(report.conflicts)
```

## 5. Query Capabilities

```python
from tinyml.domain.hardware import ExecutionMode, StorageMode

capability.check_execution_mode(report, ExecutionMode.BARE_METAL)   # True
capability.check_execution_mode(report, ExecutionMode.FREERTOS)     # False (not claimed)
capability.check_storage_mode(report, StorageMode.EMBEDDED_MODEL)   # True
capability.check_toolchain_support(report, "arm-none-eabi-gcc")     # True
capability.check_runtime_metadata(report, "tflite-micro")           # False (NOT_VERIFIED)
```

## 6. Validate

```python
report = manager.validate_profile(chip)
if not report.is_valid:
    for issue in report.issues:
        print(issue.severity, issue.error_code, issue.field_path, issue.message)
```

## 7. Error Handling

| Error code | Meaning |
|---|---|
| `HARDWARE_PROFILE_PARSE_ERROR` | File is not valid YAML/JSON |
| `HARDWARE_PROFILE_INVALID` | File root is not a mapping or a field is invalid |
| `HARDWARE_PROFILE_KIND_INVALID` | Unknown profile kind |
| `HARDWARE_NOT_FOUND` | Record does not exist |
| `HARDWARE_INHERITANCE_CYCLE` | Family parent chain loops |

## 8. Notes

- Import never overwrites silently: saving an existing id updates it (upsert).
- Timestamps are generated on import when absent.
- Unknown values must remain `null`; do not fill them to make a profile look complete.
