"""Toolchain detection for firmware builds (VS1-B).

Reuses the subprocess conventions: argument lists, ``shell=False``, timeout, captured
output. A missing tool gives ``DEPENDENCY_MISSING`` with a clear reason.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from tinyml.core.exceptions import TinyMLException


class ToolchainError(TinyMLException):
    """Toolchain detection or invocation failure."""

    default_code = "TOOLCHAIN_ERROR"


class DependencyMissingError(ToolchainError):
    """A required tool is not installed."""

    default_code = "DEPENDENCY_MISSING"


@dataclass(frozen=True)
class ToolInfo:
    """One detected tool."""

    name: str
    path: str | None
    version: str | None

    @property
    def available(self) -> bool:
        return self.path is not None

    def to_dict(self) -> dict[str, object]:
        return {"name": self.name, "path": self.path, "version": self.version}


#: Tools required for a firmware build.
REQUIRED_TOOLS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("arm-none-eabi-gcc", ("--version",)),
    ("arm-none-eabi-size", ("--version",)),
    ("arm-none-eabi-objdump", ("--version",)),
    ("cmake", ("--version",)),
    ("ninja", ("--version",)),
)

#: Extra search directories (installed toolchains that are not on PATH).
EXTRA_SEARCH_DIRS: tuple[str, ...] = (r"C:\tools\bin",)


def _find_tool(name: str) -> str | None:
    path = shutil.which(name)
    if path:
        return path
    for directory in EXTRA_SEARCH_DIRS:
        candidate = Path(directory) / (name + ".exe")
        if candidate.is_file():
            return str(candidate)
    return None


def _tool_version(path: str, args: tuple[str, ...]) -> str | None:
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argument list
            [path, *args],
            shell=False,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    output = (completed.stdout or completed.stderr or "").strip()
    return output.splitlines()[0] if output else None


def detect_toolchain() -> dict[str, ToolInfo]:
    """Detect every required tool and record its version."""
    tools: dict[str, ToolInfo] = {}
    for name, version_args in REQUIRED_TOOLS:
        path = _find_tool(name)
        version = _tool_version(path, version_args) if path else None
        tools[name] = ToolInfo(name=name, path=path, version=version)
    return tools


def require_toolchain() -> dict[str, ToolInfo]:
    """Return the toolchain or raise ``DEPENDENCY_MISSING`` listing what is absent."""
    tools = detect_toolchain()
    missing = [name for name, info in tools.items() if not info.available]
    if missing:
        raise DependencyMissingError(
            f"Missing firmware tools: {', '.join(missing)}",
            code="DEPENDENCY_MISSING",
            context={"missing": missing},
        )
    return tools


def toolchain_summary(tools: dict[str, ToolInfo]) -> dict[str, object]:
    """Compact summary for build records."""
    return {name: info.to_dict() for name, info in tools.items()}
