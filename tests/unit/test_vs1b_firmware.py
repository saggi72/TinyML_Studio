"""Unit tests for VS1-B firmware build profile, toolchain, protocol (VS1-B)."""

from __future__ import annotations

import pytest

from tinyml.adapters.firmware.protocol import (
    FrameParser,
    FrameType,
    ProtocolError,
    crc16_ccitt,
    decode_hello,
    decode_stack_report,
    decode_vector_result,
    encode_frame,
)
from tinyml.adapters.firmware.static_analysis import (
    analyse_build,
    compare_estimate_vs_static,
    parse_map_file,
    parse_size_output,
    parse_stack_usage,
    worst_case_stack,
)
from tinyml.adapters.firmware.toolchain import detect_toolchain
from tinyml.domain.firmware import (
    BuildProfile,
    BuildProfileError,
    BuildValue,
    MemoryRegion,
    ValueSource,
)
from tinyml.domain.hardware.profile import VerificationStatus


def _build_profile(**overrides) -> BuildProfile:  # noqa: ANN003
    data = {
        "profile_id": "stm32f407-discovery",
        "target_profile_id": "stm32f407-discovery-target",
        "cpu_flags": {
            "mcpu": BuildValue(
                value="cortex-m4",
                source="ST DS8626",
                verification_state=VerificationStatus.VERIFIED,
            ),
            "mfpu": BuildValue(
                value="fpv4-sp-d16",
                source="ST DS8626",
                verification_state=VerificationStatus.VERIFIED,
            ),
        },
        "memory_regions": (
            MemoryRegion(name="FLASH", origin=0x08000000, length=1024 * 1024),
            MemoryRegion(name="RAM", origin=0x20000000, length=128 * 1024),
        ),
    }
    data.update(overrides)
    return BuildProfile(**data)


# -- BuildProfile -------------------------------------------------------------


def test_build_profile_requires_ids() -> None:
    with pytest.raises(BuildProfileError, match="profile_id"):
        _build_profile(profile_id="")
    with pytest.raises(BuildProfileError, match="target_profile_id"):
        _build_profile(target_profile_id="")


def test_build_profile_rejects_fast_math() -> None:
    with pytest.raises(BuildProfileError, match="ffast-math"):
        _build_profile(compiler_warnings=("-Wall", "-ffast-math"))


def test_build_profile_rejects_unknown_keys() -> None:
    data = _build_profile().to_dict()
    data["mystery"] = "value"

    with pytest.raises(BuildProfileError, match="Unknown build profile keys"):
        BuildProfile.from_dict(data)


def test_build_profile_resolves_known_flags() -> None:
    profile = _build_profile()

    flags = profile.resolve_cpu_flags()

    assert flags["mcpu"] == "cortex-m4"
    assert flags["mfpu"] == "fpv4-sp-d16"


def test_build_profile_refuses_unknown_flag() -> None:
    profile = _build_profile(
        cpu_flags={"mfloat_abi": BuildValue(value=None, origin=ValueSource.UNKNOWN)}
    )

    with pytest.raises(BuildProfileError, match="UNKNOWN"):
        profile.resolve_cpu_flags()


def test_build_profile_user_override_is_recorded() -> None:
    profile = _build_profile(
        cpu_flags={"mfloat_abi": BuildValue(value=None, origin=ValueSource.UNKNOWN)}
    )

    flags = profile.resolve_cpu_flags(overrides={"mfloat_abi": "hard"})

    assert flags["mfloat_abi"] == "hard"


def test_build_profile_hash_is_deterministic() -> None:
    profile = _build_profile()

    assert profile.profile_hash() == profile.profile_hash()


def test_build_profile_yaml_roundtrip() -> None:
    import yaml

    profile = _build_profile()
    text = yaml.safe_dump(profile.to_dict(), sort_keys=False)

    restored = BuildProfile.from_yaml(text)

    assert restored.profile_hash() == profile.profile_hash()


# -- toolchain ----------------------------------------------------------------


def test_detect_toolchain_returns_all_tools() -> None:
    tools = detect_toolchain()

    assert "arm-none-eabi-gcc" in tools
    assert "cmake" in tools
    assert "ninja" in tools


# -- protocol -----------------------------------------------------------------


def test_frame_roundtrip() -> None:
    frame = encode_frame(FrameType.HELLO, bytes([1, 2, 3, 4, 1]))
    parser = FrameParser()

    frames = parser.feed(frame)

    assert len(frames) == 1
    assert frames[0].frame_type == FrameType.HELLO


def test_crc_failure_rejected() -> None:
    frame = bytearray(encode_frame(FrameType.HELLO, b"\x01\x02\x03\x04\x01"))
    frame[-1] ^= 0xFF
    parser = FrameParser()

    frames = parser.feed(bytes(frame))

    assert frames == []
    assert parser.crc_errors == 1


def test_truncated_frame_waits() -> None:
    frame = encode_frame(FrameType.HELLO, b"\x01\x02\x03\x04\x01")
    parser = FrameParser()

    assert parser.feed(frame[:4]) == []
    assert len(parser.feed(frame[4:])) == 1


def test_garbage_between_frames_resyncs() -> None:
    frame = encode_frame(FrameType.HELLO, b"\x01\x02\x03\x04\x01")
    parser = FrameParser()

    frames = parser.feed(b"garbage" + frame + b"more")

    assert len(frames) == 1
    assert parser.resyncs >= 1


def test_oversize_length_rejected() -> None:
    # Header claims a payload larger than the limit.
    header = b"\xAA\x55\x01\x01" + (2000).to_bytes(2, "little")
    parser = FrameParser(max_payload=1024)

    frames = parser.feed(header + b"\x00" * 10)

    assert frames == []
    assert parser.resyncs >= 1


def test_flood_limit() -> None:
    frame = encode_frame(FrameType.HELLO, b"\x01\x02\x03\x04\x01")
    parser = FrameParser(max_frames=2)

    with pytest.raises(ProtocolError, match="Frame count exceeds"):
        parser.feed(frame * 3)


def test_decode_hello() -> None:
    payload = (0x12345678).to_bytes(4, "little") + b"\x01"

    decoded = decode_hello(payload)

    assert decoded["build_hash"] == 0x12345678
    assert decoded["dwt_available"] is True


def test_decode_vector_result() -> None:
    payload = bytes([3, 2]) + (12345).to_bytes(4, "little")

    decoded = decode_vector_result(payload)

    assert decoded["vector_index"] == 3
    assert decoded["predicted_class"] == 2
    assert decoded["cycles"] == 12345


def test_decode_stack_report() -> None:
    decoded = decode_stack_report((2048).to_bytes(4, "little"))

    assert decoded["high_water_mark"] == 2048


def test_decode_truncated_payload() -> None:
    with pytest.raises(ProtocolError, match="too short"):
        decode_hello(b"\x01")


def test_crc16_known_value() -> None:
    # CRC-16/CCITT-FALSE of "123456789" is 0x29B1.
    assert crc16_ccitt(b"123456789") == 0x29B1


# -- static analysis ----------------------------------------------------------


def test_parse_size_output() -> None:
    text = (
        "   text\t   data\t    bss\t    dec\t    hex\tfilename\n"
        "  36740\t     80\t   7416\t  44236\t   accc\tfirmware.elf\n"
    )

    sections = parse_size_output(text)

    assert sections.text == 36740
    assert sections.data == 80
    assert sections.bss == 7416
    assert sections.flash_total == 36820
    assert sections.ram_total == 7496


def test_parse_map_file_attribution() -> None:
    text = """
 .text.tinyml_pipeline_run
                0x0000000008000100      0x100 build/tinyml_model.o
 .text._sinf    0x0000000008000200       0x40 C:/tools/libm.a(libm_a-sinf.o)
 .bss.g_features
                0x0000000020000000       0x70 build/tinyml_model.o
"""

    attribution = parse_map_file(text)

    names = {a.object_file for a in attribution}
    assert any("tinyml_model.o" in n for n in names)
    assert any("libm.a" in n for n in names)
    libm = next(a for a in attribution if "libm.a" in a.object_file)
    assert libm.archive_member == "libm_a-sinf.o"


def test_parse_stack_usage() -> None:
    text = (
        "main.c:42:5:main\t120\tstatic\n"
        "tinyml_dsp.c:88:5:tinyml_dsp_extract_channel\t256\tstatic\n"
    )

    usage = parse_stack_usage(text)

    assert len(usage) == 2
    assert usage[0].function == "tinyml_dsp_extract_channel"  # sorted by size desc
    assert usage[0].bytes == 256


def test_worst_case_stack_unresolvable_without_entry() -> None:
    usage = parse_stack_usage("foo.c:1:1:foo\t100\tstatic\n")

    total, resolvable = worst_case_stack(usage, entry="main")

    assert total is None
    assert resolvable is False


def test_analyse_build_without_stack_data() -> None:
    report = analyse_build("text data bss dec hex\n100 20 30 150 96 f.elf\n")

    assert report.worst_case_stack is None
    assert any("UNKNOWN" in note for note in report.notes)


def test_compare_estimate_vs_static() -> None:
    report = analyse_build("text data bss dec hex\n1000 100 3000 4100 1004 f.elf\n")
    estimate = {"ram_static_bytes": 3188, "flash_data_bytes": 1008, "stack_bytes": "UNKNOWN"}

    comparison = compare_estimate_vs_static(estimate, report)

    assert comparison["ram"]["static"] == 3100
    assert comparison["ram"]["difference"] == 3100 - 3188


# -- static analysis coverage -------------------------------------------------


def test_parse_size_output_invalid() -> None:
    from tinyml.adapters.firmware.static_analysis import StaticAnalysisError

    with pytest.raises(StaticAnalysisError, match="Cannot parse size output"):
        parse_size_output("no numbers here")


def test_map_attribution_model_and_dsp_footprint() -> None:
    text = """
 .text.tinyml_pipeline_run
                0x0000000008000100      0x100 build/tinyml_model.o
 .text._sinf    0x0000000008000200       0x40 C:/tools/libm.a(libm_a-sinf.o)
"""

    report = analyse_build("text data bss dec hex\n100 0 0 100 64 f.elf\n", map_text=text)
    footprint = report.model_and_dsp_footprint()

    # tinyml_model.o (0x100) + libm member (0x40) both counted.
    assert footprint["text"] == 0x100 + 0x40


def test_stack_usage_resolvable_with_entry() -> None:
    usage = parse_stack_usage("main.c:1:1:main\t120\tstatic\nfoo.c:2:2:foo\t80\tstatic\n")

    total, resolvable = worst_case_stack(usage, entry="main")

    assert resolvable is True
    assert total == 200


def test_static_report_to_dict() -> None:
    report = analyse_build("text data bss dec hex\n1000 100 3000 4100 1004 f.elf\n")

    data = report.to_dict()

    assert data["sections"]["text"] == 1000
    assert "model_and_dsp_footprint" in data


def test_analyse_build_with_stack_data() -> None:
    report = analyse_build(
        "text data bss dec hex\n1000 100 3000 4100 1004 f.elf\n",
        stack_text="main.c:1:1:main\t120\tstatic\n",
    )

    assert report.worst_case_stack == 120
    assert report.stack_resolvable is True
