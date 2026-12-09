# Firmware Harness Protocol (VS1-B)

**Version:** 1 · CRC-16/CCITT-FALSE

---

## 1. Frame format

```
┌──────┬──────┬─────────┬──────┬────────┬─────────┬───────┐
│ 0xAA │ 0x55 │ version │ type │ length │ payload │ CRC16 │
│ 1B   │ 1B   │ 1B      │ 1B   │ 2B LE  │ N bytes │ 2B LE │
└──────┴──────┴─────────┴──────┴────────┴─────────┴───────┘
```

| Field | Giá trị |
|---|---|
| Sync | `0xAA 0x55` |
| Version | `0x01` |
| Type | xem §2 |
| Length | uint16 little-endian, tối đa 1024 |
| CRC16 | CRC-16/CCITT-FALSE của payload |

## 2. Frame types

| Type | Value | Payload |
|---|---|---|
| HELLO | 0x01 | build_hash (4B LE), dwt_available (1B) |
| VECTOR_RESULT | 0x02 | vector_index (1B), predicted_class (1B), cycles (4B LE) |
| STACK_REPORT | 0x03 | high_water_mark (4B LE) |
| SUMMARY | 0x04 | counts |

## 3. Host parser

`adapters/firmware/protocol.py` — `FrameParser`:

| Tính năng | Chi tiết |
|---|---|
| Incremental | Feed từng chunk byte |
| Resync | Tìm sync pattern, bỏ garbage |
| CRC validation | Reject frame sai CRC, đếm `crc_errors` |
| Truncated | Chờ thêm byte |
| Oversize | Length > 1024 → drop + resync |
| Flood limit | > 100,000 frame → `PROTOCOL_FLOOD` |

## 4. Untrusted input rules

Mọi thứ từ device là **untrusted**:

- Bound mọi length (max 1024 payload).
- Validate mọi CRC.
- Tolerate truncated/garbage stream.
- Không bao giờ allocate theo length từ device mà không kiểm tra.

## 5. CRC-16/CCITT-FALSE

```python
crc = 0xFFFF
for byte in data:
    crc ^= byte << 8
    for _ in range(8):
        crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
```

Giá trị kiểm chứng: CRC của `"123456789"` = `0x29B1`.

## 6. Fallback: RAM struct

Khi không có UART route:

1. Firmware ghi kết quả vào struct cố định trong RAM (magic + version + CRC).
2. Host halt CPU qua programmer.
3. Đọc struct qua programmer.
4. **Ghi rõ channel nào tạo ra dữ liệu** (`uart` hay `ram_struct`).
