"""Firmware build adapter: subprocess build, logs, hashes, reproducibility (VS1-B).

Reuses the subprocess conventions: argument lists, ``shell=False``, timeout, captured
output. Build logs are stored with the run.
"""

from __future__ import annotations

import hashlib
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tinyml.adapters.firmware.generator import FirmwarePackage
from tinyml.adapters.firmware.toolchain import (
    DependencyMissingError,
    require_toolchain,
    toolchain_summary,
)
from tinyml.core.exceptions import TinyMLException

#: Build variants. Only -O2 and -Os are supported.
VARIANTS: dict[str, str] = {"O2": "-O2", "Os": "-Os"}

#: CPU flags for Cortex-M4F (from the BuildProfile; kept here as the default).
DEFAULT_CPU_FLAGS: tuple[str, ...] = (
    "-mcpu=cortex-m4",
    "-mthumb",
    "-mfloat-abi=hard",
    "-mfpu=fpv4-sp-d16",
)

#: Strict warnings required on firmware and generated code.
STRICT_WARNINGS: tuple[str, ...] = (
    "-Wall",
    "-Wextra",
    "-Werror",
    "-Wdouble-promotion",
    "-Wfloat-conversion",
)


class BuildError(TinyMLException):
    """Firmware build failure."""

    default_code = "BUILD_ERROR"


@dataclass
class BuildResult:
    """Outcome of one firmware build."""

    variant: str
    ok: bool
    elf: Path | None = None
    bin_file: Path | None = None
    hex_file: Path | None = None
    map_file: Path | None = None
    log: str = ""
    elf_sha256: str | None = None
    bin_sha256: str | None = None
    hex_sha256: str | None = None
    toolchain: dict[str, Any] = field(default_factory=dict)
    flags: list[str] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "variant": self.variant,
            "ok": self.ok,
            "elf": str(self.elf) if self.elf else None,
            "elf_sha256": self.elf_sha256,
            "bin_sha256": self.bin_sha256,
            "hex_sha256": self.hex_sha256,
            "toolchain": self.toolchain,
            "flags": self.flags,
            "error": self.error,
        }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run(args: list[str], cwd: Path, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(  # noqa: S603 - argument list, shell=False
        args,
        shell=False,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=cwd,
        check=False,
    )


def build_firmware(
    package: FirmwarePackage,
    *,
    variant: str = "O2",
    build_dir: Path | None = None,
    cpu_flags: tuple[str, ...] = DEFAULT_CPU_FLAGS,
) -> BuildResult:
    """Build one firmware variant with warnings as errors."""
    if variant not in VARIANTS:
        raise BuildError(
            f"Unsupported variant: {variant} (allowed: {', '.join(VARIANTS)})",
            code="BUILD_VARIANT_INVALID",
        )
    try:
        tools = require_toolchain()
    except DependencyMissingError as exc:
        raise exc

    build_dir = build_dir or (package.root / f"build_{variant}")
    build_dir.mkdir(parents=True, exist_ok=True)
    flags = [*cpu_flags, *STRICT_WARNINGS, VARIANTS[variant]]

    gcc = tools["arm-none-eabi-gcc"]
    objdump = tools["arm-none-eabi-objdump"]
    size_tool = tools["arm-none-eabi-size"]
    assert gcc.path is not None

    sources = [
        package.startup,
        package.main_c,
        package.harness_c,
        package.test_vectors_c,
        package.root / "src" / "tinyml_model.c",
        package.root / "src" / "tinyml_model_data.c",
        package.root / "src" / "tinyml_dsp.c",
    ]
    include_flags = [
        "-I" + str(package.root),
        "-I" + str(package.root / "harness"),
        "-I" + str(package.root / "src"),
    ]
    objects: list[Path] = []
    log_parts: list[str] = []

    for source in sources:
        obj = build_dir / (source.stem + ".o")
        completed = _run(
            [gcc.path, *flags, *include_flags,
             "-ffile-prefix-map=" + str(package.root) + "=.",
             "-c", str(source), "-o", str(obj)],
            cwd=package.root,
        )
        log_parts.append(f"$ gcc -c {source.name}\n{completed.stdout}{completed.stderr}")
        if completed.returncode != 0:
            return BuildResult(
                variant=variant,
                ok=False,
                log="\n".join(log_parts),
                toolchain=toolchain_summary(tools),
                flags=flags,
                error=f"compile failed: {source.name}",
            )
        objects.append(obj)

    elf = build_dir / "tinyml_firmware.elf"
    map_file = build_dir / "tinyml_firmware.map"
    link = _run(
        [
            gcc.path,
            *flags,
            "-T",
            str(package.linker),
            "-nostartfiles",
            "--specs=nano.specs",
            "--specs=nosys.specs",
            "-Wl,-Map=" + str(map_file),
            *[str(obj) for obj in objects],
            "-o",
            str(elf),
            "-lm",
        ],
        cwd=package.root,
    )
    log_parts.append(f"$ gcc link\n{link.stdout}{link.stderr}")
    if link.returncode != 0:
        return BuildResult(
            variant=variant,
            ok=False,
            log="\n".join(log_parts),
            toolchain=toolchain_summary(tools),
            flags=flags,
            error="link failed",
        )

    bin_file = build_dir / "tinyml_firmware.bin"
    hex_file = build_dir / "tinyml_firmware.hex"
    objcopy = tools.get("arm-none-eabi-objcopy")
    if objcopy is None or objcopy.path is None:
        objcopy_path = str(Path(gcc.path).parent / "arm-none-eabi-objcopy.exe")
    else:
        objcopy_path = objcopy.path
    _run([objcopy_path, "-O", "binary", str(elf), str(bin_file)], cwd=package.root)
    _run([objcopy_path, "-O", "ihex", str(elf), str(hex_file)], cwd=package.root)

    size_output = _run([size_tool.path, str(elf)], cwd=package.root)  # type: ignore[arg-type]
    log_parts.append(f"$ size\n{size_output.stdout}")
    _run([objdump.path, "-h", str(elf)], cwd=package.root)  # type: ignore[union-attr]

    return BuildResult(
        variant=variant,
        ok=True,
        elf=elf,
        bin_file=bin_file if bin_file.is_file() else None,
        hex_file=hex_file if hex_file.is_file() else None,
        map_file=map_file if map_file.is_file() else None,
        log="\n".join(log_parts),
        elf_sha256=_sha256(elf),
        bin_sha256=_sha256(bin_file) if bin_file.is_file() else None,
        hex_sha256=_sha256(hex_file) if hex_file.is_file() else None,
        toolchain=toolchain_summary(tools),
        flags=flags,
    )


def check_reproducibility(
    package: FirmwarePackage, *, variant: str = "O2"
) -> dict[str, Any]:
    """Build twice in different directories and compare binary hashes."""
    first = build_firmware(package, variant=variant, build_dir=package.root / "build_a")
    second = build_firmware(package, variant=variant, build_dir=package.root / "build_b")
    if not first.ok or not second.ok:
        return {
            "reproducible": False,
            "reason": first.error or second.error,
        }
    identical = first.elf_sha256 == second.elf_sha256
    return {
        "reproducible": identical,
        "first_elf_sha256": first.elf_sha256,
        "second_elf_sha256": second.elf_sha256,
        "differences": [] if identical else ["elf hash differs between builds"],
    }
