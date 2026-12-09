"""Installation detection helpers.

Python packages are detected with ``importlib.util.find_spec`` (no heavy import at start).
External tools run via subprocess with argument lists, ``shell=False``, timeout and captured
output. No network access.
"""

from __future__ import annotations

import importlib.util
import subprocess
from datetime import UTC, datetime

from tinyml.domain.runtime.adapter import (
    DetectionContext,
    RuntimeInstallationRecord,
)
from tinyml.domain.runtime.status import RuntimeInstallationStatus

MAX_EVIDENCE_CHARS = 2000


def detect_python_package(
    runtime_id: str, package_name: str, *, method: str = "importlib.find_spec"
) -> RuntimeInstallationRecord:
    """Detect a Python package without importing it."""
    try:
        spec = importlib.util.find_spec(package_name)
    except (ImportError, ValueError):
        spec = None
    if spec is None:
        return RuntimeInstallationRecord(
            runtime_id=runtime_id,
            status=RuntimeInstallationStatus.NOT_INSTALLED,
            method=method,
            evidence=f"package {package_name!r} not found",
        )
    version = _package_version(package_name)
    return RuntimeInstallationRecord(
        runtime_id=runtime_id,
        status=RuntimeInstallationStatus.AVAILABLE,
        detected_version=version,
        path=getattr(spec, "origin", None),
        method=method,
        evidence=f"package {package_name!r} found",
    )


def _package_version(package_name: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(package_name)
    except Exception:  # noqa: BLE001 - metadata is best-effort
        return None


def detect_external_tool(
    runtime_id: str,
    tool_name: str,
    ctx: DetectionContext,
    *,
    version_args: tuple[str, ...] = ("--version",),
) -> RuntimeInstallationRecord:
    """Detect an external tool by running it with a version argument."""
    configured = ctx.configured_paths.get(tool_name)
    command = [configured] if configured else [tool_name]
    try:
        completed = subprocess.run(  # noqa: S603 - argument list, shell=False
            [*command, *version_args],
            shell=False,
            capture_output=True,
            text=True,
            timeout=ctx.timeout_seconds,
            check=False,
        )
    except FileNotFoundError:
        return RuntimeInstallationRecord(
            runtime_id=runtime_id,
            status=RuntimeInstallationStatus.NOT_INSTALLED,
            method="subprocess",
            evidence=f"tool {tool_name!r} not found",
        )
    except subprocess.TimeoutExpired:
        return RuntimeInstallationRecord(
            runtime_id=runtime_id,
            status=RuntimeInstallationStatus.UNKNOWN,
            method="subprocess",
            evidence=f"tool {tool_name!r} timed out after {ctx.timeout_seconds}s",
        )
    except OSError as exc:
        return RuntimeInstallationRecord(
            runtime_id=runtime_id,
            status=RuntimeInstallationStatus.UNKNOWN,
            method="subprocess",
            evidence=f"tool {tool_name!r} failed to start: {exc}",
        )

    output = (completed.stdout or completed.stderr or "").strip()[:MAX_EVIDENCE_CHARS]
    if completed.returncode != 0:
        return RuntimeInstallationRecord(
            runtime_id=runtime_id,
            status=RuntimeInstallationStatus.UNKNOWN,
            method="subprocess",
            evidence=f"exit code {completed.returncode}: {output}",
        )
    return RuntimeInstallationRecord(
        runtime_id=runtime_id,
        status=RuntimeInstallationStatus.AVAILABLE,
        detected_version=output.splitlines()[0] if output else None,
        path=configured,
        method="subprocess",
        timestamp=datetime.now(UTC),
        evidence=output,
    )
