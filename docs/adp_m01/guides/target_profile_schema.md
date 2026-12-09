# TARGET PROFILE SCHEMA GUIDE

**Version:** ADP-M01

---

## 1. File Layout

```
profiles/mcu/                     # legacy flat HardwareProfile samples
profiles/mcu/hierarchy/           # ADP-M01 hierarchy profiles
    stm32f407_architecture.yaml
    stm32f4_family.yaml
    stm32f407vg_chip.yaml
    stm32f407_discovery_board.yaml
    esp32s3_architecture.yaml
    esp32s3_family.yaml
    esp32s3_chip.yaml
    esp32s3_devkitc1_board.yaml
```

## 2. Architecture Profile

```yaml
architecture_id: arm-cortex-m4
name: ARM Cortex-M4
instruction_set: ARMv7E-M
word_size_bits: 32
endianness: LITTLE
address_space_bits: 32
supported_abi: [AAPCS]
schema_version: 1
verification_status: VERIFIED
source: ST RM0090 / DS8626
evidence:
  - source_type: datasheet
    source_name: ST DS8626 STM32F405xx/407xx
    document_version: DS8626 Rev 12
```

## 3. Family Profile

```yaml
family_id: stm32f4
name: STM32F4
architecture_id: arm-cortex-m4
parent_family_id: null
schema_version: 1
verification_status: VERIFIED
```

## 4. Chip Profile

```yaml
chip_id: stm32f407vg
manufacturer: STMicroelectronics
family_id: stm32f4
architecture_id: arm-cortex-m4
part_number: STM32F407VGT6
cpu:
  frequency_hz: 168000000
  core_count: 1
  fpu: true
  dsp: true
  simd: null            # unknown stays null
memory:
  internal_ram_bytes: 196608
  internal_flash_bytes: 1048576
  application_ram_budget_bytes: null   # never inferred
execution_modes: [BARE_METAL]
storage_modes: [EMBEDDED_MODEL, INTERNAL_FLASH]
communication_interfaces: [UART, SPI, I2C, CAN, USB, ETHERNET]
toolchain_capabilities:
  - compiler_id: arm-none-eabi-gcc
    compiler_family: GCC
runtime_capabilities: []   # NOT_VERIFIED
schema_version: 1
verification_status: PARTIALLY_VERIFIED
last_verified_at: null
```

## 5. Board Profile

```yaml
board_id: stm32f407-discovery
manufacturer: STMicroelectronics
name: STM32F407 Discovery
chip_id: stm32f407vg
board_revision: MB997
communication_interfaces: [UART, SPI, I2C, CAN, USB]   # subset of chip
debug_interfaces: [ST-LINK/V2-A]
programming_interfaces: [SWD, JTAG]
metadata:
  note: Ethernet PHY not fitted
schema_version: 1
verification_status: PARTIALLY_VERIFIED
```

## 6. Target Profile

Targets are normally produced by `build_target_from_hierarchy()` rather than written by
hand. A persisted target looks like:

```yaml
target_id: stm32f407-discovery-target
name: STM32F407 Discovery
target_type: MCU
architecture_id: arm-cortex-m4
family_id: stm32f4
chip_id: stm32f407vg
board_id: stm32f407-discovery
effective_capabilities:
  frequency_hz: 168000000
  fpu: true
  communication_interfaces: [CAN, I2C, SPI, UART, USB]
effective_resources:
  internal_ram_bytes: 196608
  internal_flash_bytes: 1048576
supported_execution_modes: [BARE_METAL]
supported_storage_modes: [EMBEDDED_MODEL, INTERNAL_FLASH]
supported_toolchains: [arm-none-eabi-gcc]
supported_runtimes: []
profile_version: 1
schema_version: 1
verification_status: PARTIALLY_VERIFIED
```

## 7. Rules

| Rule | Detail |
|---|---|
| Units | Bytes for capacity, Hz for frequency |
| Unknown | Use `null`; never invent values |
| Verification | Important fields need a status; evidence optional but recommended |
| Board vs chip | Board may restrict, never extend |
| Budgets | Application budgets are separate from physical capacity |
| Timestamps | `created_at`/`updated_at` optional in files; generated on import |

## 8. Validation

`TargetProfileValidator` returns structured issues with `error_code`, `severity`,
`field_path`, `message`, `context`, `suggested_resolution`.

Severities: `CRITICAL`, `ERROR`, `WARNING`, `INFO`. Missing optional information is a
`WARNING`, not an `ERROR`.
