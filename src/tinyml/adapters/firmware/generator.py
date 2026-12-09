"""Firmware package generation (VS1-B, ADP-M07 bare-metal subset).

Deterministic: same inputs + generator version give byte-identical firmware sources.
No ``__DATE__``/``__TIME__``, no absolute paths in the binary.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tinyml.adapters.codegen.native_c_generator import _format_float
from tinyml.core.exceptions import TinyMLException

FIRMWARE_GENERATOR_VERSION = "vs1b-1.0.0"

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


class FirmwareError(TinyMLException):
    """Firmware generation failure."""

    default_code = "FIRMWARE_ERROR"


@dataclass(frozen=True)
class FirmwarePackage:
    """Paths of a generated firmware package."""

    root: Path
    cmake: Path
    toolchain_file: Path
    linker: Path
    startup: Path
    main_c: Path
    harness_c: Path
    harness_h: Path
    test_vectors_c: Path
    readme: Path

    def all_sources(self) -> tuple[Path, ...]:
        return (self.startup, self.main_c, self.harness_c, self.test_vectors_c)


def _header_comment(artifact_hash: str, spec_hash: str) -> str:
    return (
        f"/* TinyML Studio generated firmware file — DO NOT EDIT.\n"
        f" * Generator version: {FIRMWARE_GENERATOR_VERSION}\n"
        f" * Artifact SHA-256: {artifact_hash}\n"
        f" * Spec hash: {spec_hash}\n"
        f" */\n"
    )


def _emit_test_vectors(
    vectors: list[dict[str, Any]], artifact_hash: str, spec_hash: str
) -> str:
    """Emit test vectors as const arrays: windows, expected classes, expected scores."""
    lines = [
        _header_comment(artifact_hash, spec_hash),
        '#include "tinyml_test_vectors.h"',
        "",
        f"const int tinyml_vector_count = {len(vectors)};",
        f"const int tinyml_vector_samples = {vectors[0]['n_samples']};",
        f"const int tinyml_vector_channels = {vectors[0]['n_channels']};",
        f"const int tinyml_vector_classes = {len(vectors[0]['expected_scores'])};",
        "",
    ]
    # Windows: one flat array per vector.
    for index, vector in enumerate(vectors):
        flat = ", ".join(_format_float(v) for row in vector["window"] for v in row)
        lines.append(f"const float tinyml_vector_window_{index}[] = {{{flat}}};")
    lines.append("")
    lines.append("const float *const tinyml_vector_windows[] = {")
    lines.append(
        "    " + ", ".join(f"tinyml_vector_window_{i}" for i in range(len(vectors)))
    )
    lines.append("};")
    lines.append("")
    # Expected classes (host-C reference).
    lines.append(
        "const int tinyml_vector_expected_class[] = {"
        + ", ".join(str(v["expected_class"]) for v in vectors)
        + "};"
    )
    # Expected scores (host-C reference).
    for index, vector in enumerate(vectors):
        scores = ", ".join(_format_float(s) for s in vector["expected_scores"])
        lines.append(f"const float tinyml_vector_expected_scores_{index}[] = {{{scores}}};")
    lines.append("const float *const tinyml_vector_expected_scores[] = {")
    lines.append(
        "    "
        + ", ".join(f"tinyml_vector_expected_scores_{i}" for i in range(len(vectors)))
    )
    lines.append("};")
    return "\n".join(lines) + "\n"


def _emit_test_vectors_header(artifact_hash: str, spec_hash: str) -> str:
    return (
        _header_comment(artifact_hash, spec_hash)
        + """
#ifndef TINYML_TEST_VECTORS_H
#define TINYML_TEST_VECTORS_H

extern const int tinyml_vector_count;
extern const int tinyml_vector_samples;
extern const int tinyml_vector_channels;
extern const int tinyml_vector_classes;
extern const float *const tinyml_vector_windows[];
extern const int tinyml_vector_expected_class[];
extern const float *const tinyml_vector_expected_scores[];

#endif /* TINYML_TEST_VECTORS_H */
"""
    )


def _emit_main_c(artifact_hash: str, spec_hash: str) -> str:
    return (
        _header_comment(artifact_hash, spec_hash)
        + """
#include "tinyml_harness.h"
#include "tinyml_model.h"
#include "tinyml_test_vectors.h"

#include <stdint.h>

static float g_scores[32];

static void send_hello(void) {
    uint8_t payload[16];
    uint32_t build_hash = 0x12345678u; /* replaced by the build record at flash time */
    payload[0] = (uint8_t)(build_hash & 0xFFu);
    payload[1] = (uint8_t)((build_hash >> 8) & 0xFFu);
    payload[2] = (uint8_t)((build_hash >> 16) & 0xFFu);
    payload[3] = (uint8_t)((build_hash >> 24) & 0xFFu);
    payload[4] = (uint8_t)tinyml_dwt_available();
    tinyml_frame_send(TINYML_FRAME_HELLO, payload, 5);
}

static void run_vectors(void) {
    int index;
    for (index = 0; index < tinyml_vector_count; ++index) {
        uint32_t start = tinyml_dwt_cycles();
        int predicted = tinyml_pipeline_run(
            tinyml_vector_windows[index],
            (size_t)tinyml_vector_samples,
            (size_t)tinyml_vector_channels,
            g_scores,
            (size_t)tinyml_vector_classes
        );
        uint32_t elapsed = tinyml_dwt_cycles() - start;
        uint8_t payload[16];
        payload[0] = (uint8_t)index;
        payload[1] = (uint8_t)predicted;
        payload[2] = (uint8_t)(elapsed & 0xFFu);
        payload[3] = (uint8_t)((elapsed >> 8) & 0xFFu);
        payload[4] = (uint8_t)((elapsed >> 16) & 0xFFu);
        payload[5] = (uint8_t)((elapsed >> 24) & 0xFFu);
        tinyml_frame_send(TINYML_FRAME_VECTOR_RESULT, payload, 6);
    }
}

static void send_stack_report(void) {
    uint32_t watermark = tinyml_stack_high_water_mark();
    uint8_t payload[4];
    payload[0] = (uint8_t)(watermark & 0xFFu);
    payload[1] = (uint8_t)((watermark >> 8) & 0xFFu);
    payload[2] = (uint8_t)((watermark >> 16) & 0xFFu);
    payload[3] = (uint8_t)((watermark >> 24) & 0xFFu);
    tinyml_frame_send(TINYML_FRAME_STACK_REPORT, payload, 4);
}

int main(void) {
    tinyml_uart_init(115200u);
    (void)tinyml_dwt_init();
    tinyml_stack_paint();
    send_hello();
    run_vectors();
    send_stack_report();
    for (;;) {
        /* Idle: results already streamed. */
    }
}
"""
    )


def _emit_cmake(artifact_hash: str, spec_hash: str) -> str:
    return (
        _header_comment(artifact_hash, spec_hash).replace("/*", "#").replace("*/", "")
        + """
cmake_minimum_required(VERSION 3.20)
project(tinyml_firmware C ASM)

set(CMAKE_TOOLCHAIN_FILE ${CMAKE_CURRENT_SOURCE_DIR}/toolchain.cmake)

set(SOURCES
    startup_stm32f407.c
    main.c
    harness/tinyml_harness.c
    test_vectors.c
    src/tinyml_model.c
    src/tinyml_model_data.c
    src/tinyml_dsp.c
)

add_executable(tinyml_firmware ${SOURCES})

target_compile_options(tinyml_firmware PRIVATE
    -mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16
    -Wall -Wextra -Werror -Wdouble-promotion -Wfloat-conversion
    -ffile-prefix-map=${CMAKE_CURRENT_SOURCE_DIR}=.
)

target_link_options(tinyml_firmware PRIVATE
    -mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16
    -T${CMAKE_CURRENT_SOURCE_DIR}/stm32f407.ld
    -nostdlib -nostartfiles
    --specs=nano.specs
    -Wl,-Map=tinyml_firmware.map
)

set_target_properties(tinyml_firmware PROPERTIES SUFFIX ".elf")
"""
    )


def _emit_toolchain_file(artifact_hash: str, spec_hash: str) -> str:
    return (
        _header_comment(artifact_hash, spec_hash).replace("/*", "#").replace("*/", "")
        + """
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR arm)
set(CMAKE_C_COMPILER arm-none-eabi-gcc)
set(CMAKE_ASM_COMPILER arm-none-eabi-gcc)
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
"""
    )


def _emit_readme(artifact_hash: str, spec_hash: str) -> str:
    return f"""# TinyML Studio — VS1-B firmware package

Generated by TinyML Studio {FIRMWARE_GENERATOR_VERSION}.
Artifact SHA-256: `{artifact_hash}`
Spec hash: `{spec_hash}`

## Toolchain

- `arm-none-eabi-gcc` (Arm GNU Toolchain)
- CMake >= 3.20
- Ninja or Make

## Build

```powershell
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build
```

## Wiring

- USART2 TX: PA2, RX: PA3 (AF7), 115200 8N1.
- The on-board ST-LINK/V2-A on the STM32F407 Discovery does **not** expose a virtual COM
  port. Use an external USB-UART adapter on PA2/PA3, or the RAM-struct fallback.

## What is and is not verified

- Verified: the generated C compiles for Cortex-M4F and the host parity gate passed.
- Not verified until flashed: on-target parity, cycle counts, stack watermark.
"""


def generate_firmware_package(
    output_dir: Path,
    vectors: list[dict[str, Any]],
    *,
    artifact_hash: str,
    spec_hash: str,
    generated_src: Path | None = None,
) -> FirmwarePackage:
    """Generate the firmware package deterministically.

    ``generated_src`` is the VS1-A generated C directory; its files are copied into
    ``firmware/src/`` so the package is self-contained.
    """
    root = output_dir / "firmware"
    harness_dir = root / "harness"
    src_dir = root / "src"
    for directory in (root, harness_dir, src_dir):
        directory.mkdir(parents=True, exist_ok=True)

    if generated_src is not None:
        for name in (
            "tinyml_model.c",
            "tinyml_model.h",
            "tinyml_model_data.c",
            "tinyml_model_data.h",
            "tinyml_dsp.c",
            "tinyml_dsp.h",
        ):
            source = generated_src / name
            if source.is_file():
                shutil.copy2(source, src_dir / name)

    cmake = root / "CMakeLists.txt"
    toolchain_file = root / "toolchain.cmake"
    linker = root / "stm32f407.ld"
    startup = root / "startup_stm32f407.c"
    main_c = root / "main.c"
    harness_c = harness_dir / "tinyml_harness.c"
    harness_h = harness_dir / "tinyml_harness.h"
    test_vectors_c = root / "test_vectors.c"
    test_vectors_h = root / "tinyml_test_vectors.h"
    readme = root / "README.md"

    cmake.write_text(_emit_cmake(artifact_hash, spec_hash), encoding="utf-8")
    toolchain_file.write_text(_emit_toolchain_file(artifact_hash, spec_hash), encoding="utf-8")
    linker.write_text(
        (TEMPLATES_DIR / "stm32f407.ld").read_text(encoding="utf-8"), encoding="utf-8"
    )
    startup.write_text(
        (TEMPLATES_DIR / "startup_stm32f407.c").read_text(encoding="utf-8"), encoding="utf-8"
    )
    main_c.write_text(_emit_main_c(artifact_hash, spec_hash), encoding="utf-8")
    harness_c.write_text(
        (TEMPLATES_DIR / "tinyml_harness.c").read_text(encoding="utf-8"), encoding="utf-8"
    )
    harness_h.write_text(
        (TEMPLATES_DIR / "tinyml_harness.h").read_text(encoding="utf-8"), encoding="utf-8"
    )
    test_vectors_c.write_text(
        _emit_test_vectors(vectors, artifact_hash, spec_hash), encoding="utf-8"
    )
    test_vectors_h.write_text(
        _emit_test_vectors_header(artifact_hash, spec_hash), encoding="utf-8"
    )
    readme.write_text(_emit_readme(artifact_hash, spec_hash), encoding="utf-8")

    return FirmwarePackage(
        root=root,
        cmake=cmake,
        toolchain_file=toolchain_file,
        linker=linker,
        startup=startup,
        main_c=main_c,
        harness_c=harness_c,
        harness_h=harness_h,
        test_vectors_c=test_vectors_c,
        readme=readme,
    )


def compute_firmware_hash(package: FirmwarePackage) -> str:
    """Hash of all generated firmware source contents (determinism check)."""
    digest = hashlib.sha256()
    for path in sorted(package.all_sources()):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def build_record(
    package: FirmwarePackage,
    *,
    variant: str,
    flags: list[str],
    toolchain: dict[str, Any],
    artifact_hash: str,
    spec_hash: str,
    build_profile_hash: str,
) -> dict[str, Any]:
    """Build record with source hashes and provenance."""
    source_hashes = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in package.all_sources()
    }
    return {
        "variant": variant,
        "flags": flags,
        "toolchain": toolchain,
        "artifact_sha256": artifact_hash,
        "spec_hash": spec_hash,
        "build_profile_hash": build_profile_hash,
        "generator_version": FIRMWARE_GENERATOR_VERSION,
        "source_hashes": source_hashes,
    }


def write_build_record(record: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
