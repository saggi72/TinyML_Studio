"""Programmer adapter: flash + verify only (VS1-B, ADP-M09 subset).

Never touches option bytes or readout protection. Never issues a mass erase.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from tinyml.core.exceptions import TinyMLException


class ProgrammerError(TinyMLException):
    """Programmer invocation failure."""

    default_code = "PROGRAMMER_ERROR"


class DependencyMissingError(ProgrammerError):
    """The programmer CLI is not installed."""

    default_code = "DEPENDENCY_MISSING"


#: Programmer CLI candidates.
PROGRAMMER_NAMES: tuple[str, ...] = ("STM32_Programmer_CLI", "STM32_Programmer_CLI.exe")

#: Operations that are never allowed.
FORBIDDEN_OPERATIONS: tuple[str, ...] = (
    "-ob",
    "--option-bytes",
    "-masserase",
    "--mass-erase",
    "-rdu",
    "--read-unprotect",
)


def find_programmer() -> str | None:
    """Return the programmer CLI path, or None."""
    for name in PROGRAMMER_NAMES:
        path = shutil.which(name)
        if path:
            return path
    return None


def _check_arguments(args: list[str]) -> None:
    """Refuse any forbidden operation."""
    for arg in args:
        for forbidden in FORBIDDEN_OPERATIONS:
            if arg.lower().startswith(forbidden.lower()):
                raise ProgrammerError(
                    f"Forbidden programmer operation: {arg}",
                    code="PROGRAMMER_FORBIDDEN_OPERATION",
                )


def read_device_identity(programmer: str) -> dict[str, str]:
    """Read the device identity in a read-only call."""
    completed = subprocess.run(  # noqa: S603 - argument list, shell=False
        [programmer, "-c", "port=SWD", "mode=UR", "--getID"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    output = completed.stdout + completed.stderr
    identity: dict[str, str] = {}
    for line in output.splitlines():
        if "Device ID" in line or "IDCODE" in line:
            identity["idcode"] = line.split(":")[-1].strip()
        if "Flash size" in line:
            identity["flash_size"] = line.split(":")[-1].strip()
    return identity


def flash_firmware(elf: Path, *, programmer: str | None = None) -> dict[str, str]:
    """Flash and verify. Never touches option bytes or readout protection."""
    programmer = programmer or find_programmer()
    if programmer is None:
        raise DependencyMissingError(
            "STM32CubeProgrammer CLI not found",
            code="DEPENDENCY_MISSING",
            context={"package": "STM32_Programmer_CLI"},
        )
    if not elf.is_file():
        raise ProgrammerError(
            f"Firmware not found: {elf}",
            code="PROGRAMMER_FIRMWARE_NOT_FOUND",
        )

    args = [programmer, "-c", "port=SWD", "-w", str(elf), "-v", "-rst"]
    _check_arguments(args)
    completed = subprocess.run(  # noqa: S603 - argument list, shell=False
        args,
        shell=False,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    output = completed.stdout + completed.stderr
    if completed.returncode != 0:
        raise ProgrammerError(
            "Flash failed",
            code="PROGRAMMER_FLASH_ERROR",
            context={"output": output[-2000:]},
        )
    verified = "verified" in output.lower() or "verification" in output.lower()
    return {
        "status": "VERIFIED" if verified else "FLASHED_UNVERIFIED",
        "output": output[-2000:],
    }
