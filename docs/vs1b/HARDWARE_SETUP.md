# Hardware Setup (VS1-B)

---

## 1. Tools cần cài

| Tool | Version đã verify | Ghi chú |
|---|---|---|
| `arm-none-eabi-gcc` | Arm GNU Toolchain 14.2.1 | Cross-compiler |
| `arm-none-eabi-size` | GNU size 2.43.1 | Static analysis |
| `arm-none-eabi-objdump` | GNU objdump 2.43.1 | Section inspection |
| CMake | 4.5.1 | Build system |
| Ninja | 1.13.2 | Build backend |
| `STM32_Programmer_CLI` | — | Flash (B2 only) |
| `pyserial` | optional | UART readout (B2 only) |

**Không có tool** → `DEPENDENCY_MISSING` với lý do rõ ràng. Test skip với lý do đó,
không bao giờ báo PASS.

## 2. Board

**STM32F407VG Discovery** (MB997) — board của ADP-M01 reference profile.

| Thông số | Giá trị | Nguồn |
|---|---|---|
| Flash | 1 MB @ 0x08000000 | ST DS8626 Rev 12 |
| SRAM | 192 KB @ 0x20000000 | ST DS8626 Rev 12 |
| Core | Cortex-M4F, FPU single-precision | ST DS8626 Rev 12 |
| Debugger | ST-LINK/V2-A on-board | ST UM1472 |

## 3. UART route

**Cảnh báo quan trọng:** ST-LINK/V2-A trên board Discovery **không** expose virtual COM port.

| Cách | Chi tiết |
|---|---|
| **Khuyến nghị** | USB-UART adapter ngoài trên PA2 (TX) / PA3 (RX), AF7, 115200 8N1 |
| **Fallback** | Đọc struct kết quả cố định trong RAM qua programmer sau khi halt |

Pin PA2/PA3 là USART2 theo bảng alternate function trong ST DS8626.

## 4. Wiring

```
USB-UART adapter          STM32F407 Discovery
─────────────────         ───────────────────
TX  ──────────────────►   PA3 (USART2_RX)
RX  ◄──────────────────   PA2 (USART2_TX)
GND ──────────────────    GND
```

**Không nối VCC** nếu board đã được cấp nguồn riêng.

## 5. Build flags

```
-mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16
-Wall -Wextra -Werror -Wdouble-promotion -Wfloat-conversion
-ffile-prefix-map=<root>=.
```

**Không dùng `-ffast-math`** — nó phá float parity.

## 6. Memory regions

Từ linker script (`stm32f407.ld`):

```
FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 1024K
RAM   (rwx) : ORIGIN = 0x20000000, LENGTH = 128K
_estack = ORIGIN(RAM) + LENGTH(RAM)
```

Stack: 4 KB reserved ở đỉnh RAM.

## 7. Board khác

Board khác (ví dụ Cortex-M3 không FPU) cần **target profile và BuildProfile riêng**
trước B2. Không được ép vào flags của F407.
