"""Firmware frame protocol parser (VS1-B 5.9).

Everything from the device is untrusted input: every length is bounded, every CRC is
validated, and truncated or garbage streams are tolerated.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum

from tinyml.core.exceptions import TinyMLException

SYNC_BYTES = b"\xAA\x55"
PROTOCOL_VERSION = 1

#: Hard limits for untrusted device input.
MAX_FRAME_PAYLOAD = 1024
MAX_TOTAL_FRAMES = 100_000


class ProtocolError(TinyMLException):
    """Frame protocol failure."""

    default_code = "PROTOCOL_ERROR"


class FrameType(IntEnum):
    """Frame types sent by the firmware harness."""

    HELLO = 0x01
    VECTOR_RESULT = 0x02
    STACK_REPORT = 0x03
    SUMMARY = 0x04


@dataclass(frozen=True)
class Frame:
    """One decoded frame."""

    frame_type: FrameType
    payload: bytes
    version: int = PROTOCOL_VERSION

    def to_dict(self) -> dict[str, object]:
        return {
            "type": self.frame_type.name,
            "payload_hex": self.payload.hex(),
            "version": self.version,
        }


def crc16_ccitt(data: bytes) -> int:
    """CRC-16/CCITT-FALSE, matching the firmware implementation."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def encode_frame(frame_type: FrameType, payload: bytes) -> bytes:
    """Encode one frame: sync, version, type, length, payload, CRC."""
    if len(payload) > MAX_FRAME_PAYLOAD:
        raise ProtocolError(
            f"Payload exceeds {MAX_FRAME_PAYLOAD} bytes",
            code="PROTOCOL_PAYLOAD_TOO_LARGE",
        )
    header = SYNC_BYTES + bytes([PROTOCOL_VERSION, int(frame_type)])
    header += struct.pack("<H", len(payload))
    crc = crc16_ccitt(payload)
    return header + payload + struct.pack("<H", crc)


class FrameParser:
    """Incremental frame parser with resync and limits."""

    def __init__(
        self,
        *,
        max_payload: int = MAX_FRAME_PAYLOAD,
        max_frames: int = MAX_TOTAL_FRAMES,
    ) -> None:
        self._buffer = bytearray()
        self._max_payload = max_payload
        self._max_frames = max_frames
        self._frame_count = 0
        self.crc_errors = 0
        self.resyncs = 0

    def feed(self, data: bytes) -> list[Frame]:
        """Feed raw bytes and return every complete, valid frame."""
        self._buffer.extend(data)
        frames: list[Frame] = []
        while True:
            frame = self._next_frame()
            if frame is None:
                break
            frames.append(frame)
            self._frame_count += 1
            if self._frame_count > self._max_frames:
                raise ProtocolError(
                    f"Frame count exceeds {self._max_frames}",
                    code="PROTOCOL_FLOOD",
                )
        return frames

    def _next_frame(self) -> Frame | None:
        buffer = self._buffer
        # Resync: find the sync pattern.
        start = buffer.find(SYNC_BYTES)
        if start < 0:
            # Keep the last byte in case it is the first half of a sync pattern.
            if len(buffer) > 1:
                del buffer[:-1]
            return None
        if start > 0:
            del buffer[:start]
            self.resyncs += 1
        if len(buffer) < 6:
            return None  # header incomplete

        version = buffer[2]
        frame_type_raw = buffer[3]
        length = struct.unpack("<H", bytes(buffer[4:6]))[0]
        if length > self._max_payload:
            # Oversize length: drop the sync and resync.
            del buffer[:2]
            self.resyncs += 1
            return None
        total = 6 + length + 2
        if len(buffer) < total:
            return None  # payload incomplete

        payload = bytes(buffer[6 : 6 + length])
        crc_received = struct.unpack("<H", bytes(buffer[6 + length : total]))[0]
        if crc16_ccitt(payload) != crc_received:
            self.crc_errors += 1
            del buffer[:2]
            self.resyncs += 1
            return None
        try:
            frame_type = FrameType(frame_type_raw)
        except ValueError as exc:
            raise ProtocolError(
                f"Unknown frame type: {frame_type_raw}",
                code="PROTOCOL_UNKNOWN_TYPE",
            ) from exc
        del buffer[:total]
        return Frame(frame_type=frame_type, payload=payload, version=version)


def decode_hello(payload: bytes) -> dict[str, object]:
    """Decode a HELLO payload."""
    if len(payload) < 5:
        raise ProtocolError("HELLO payload too short", code="PROTOCOL_TRUNCATED")
    build_hash = struct.unpack("<I", payload[0:4])[0]
    return {"build_hash": build_hash, "dwt_available": bool(payload[4])}


def decode_vector_result(payload: bytes) -> dict[str, object]:
    """Decode a VECTOR_RESULT payload."""
    if len(payload) < 6:
        raise ProtocolError("VECTOR_RESULT payload too short", code="PROTOCOL_TRUNCATED")
    index, predicted = payload[0], payload[1]
    cycles = struct.unpack("<I", payload[2:6])[0]
    return {"vector_index": index, "predicted_class": predicted, "cycles": cycles}


def decode_stack_report(payload: bytes) -> dict[str, object]:
    """Decode a STACK_REPORT payload."""
    if len(payload) < 4:
        raise ProtocolError("STACK_REPORT payload too short", code="PROTOCOL_TRUNCATED")
    return {"high_water_mark": struct.unpack("<I", payload[0:4])[0]}
