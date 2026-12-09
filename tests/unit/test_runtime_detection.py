"""Unit tests for installation detection (ADP-M03)."""

from __future__ import annotations

import subprocess
from unittest.mock import patch

from tinyml.adapters.runtime.detection import detect_external_tool, detect_python_package
from tinyml.domain.runtime import DetectionContext, RuntimeInstallationStatus


def _completed(stdout: str = "", stderr: str = "", returncode: int = 0, args=None):  # noqa: ANN001
    return subprocess.CompletedProcess(
        args=args or ["tool"], returncode=returncode, stdout=stdout, stderr=stderr
    )


# -- python packages ----------------------------------------------------------


def test_detect_installed_package() -> None:
    record = detect_python_package("test", "json")

    assert record.status == RuntimeInstallationStatus.AVAILABLE
    assert record.method == "importlib.find_spec"


def test_detect_missing_package() -> None:
    record = detect_python_package("test", "definitely_not_a_real_package_xyz")

    assert record.status == RuntimeInstallationStatus.NOT_INSTALLED


def test_detect_package_does_not_import() -> None:
    """Detection must not import heavy frameworks."""
    with patch("importlib.util.find_spec", return_value=None) as mock_find:
        record = detect_python_package("test", "tensorflow")

    mock_find.assert_called_once_with("tensorflow")
    assert record.status == RuntimeInstallationStatus.NOT_INSTALLED


# -- external tools -----------------------------------------------------------


def test_detect_external_tool_found() -> None:
    with patch("subprocess.run", return_value=_completed(stdout="v1.2.3\n")):
        record = detect_external_tool("test", "tool", DetectionContext())

    assert record.status == RuntimeInstallationStatus.AVAILABLE
    assert record.detected_version == "v1.2.3"


def test_detect_external_tool_not_found() -> None:
    with patch("subprocess.run", side_effect=FileNotFoundError):
        record = detect_external_tool("test", "missing-tool", DetectionContext())

    assert record.status == RuntimeInstallationStatus.NOT_INSTALLED


def test_detect_external_tool_timeout() -> None:
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="tool", timeout=1)):
        record = detect_external_tool("test", "slow-tool", DetectionContext(timeout_seconds=1))

    assert record.status == RuntimeInstallationStatus.UNKNOWN
    assert "timed out" in record.evidence


def test_detect_external_tool_nonzero_exit() -> None:
    with patch("subprocess.run", return_value=_completed(stderr="error", returncode=1)):
        record = detect_external_tool("test", "tool", DetectionContext())

    assert record.status == RuntimeInstallationStatus.UNKNOWN


def test_detect_external_tool_uses_configured_path() -> None:
    with patch(
        "subprocess.run", return_value=_completed(stdout="v1", args=["/custom/tool"])
    ) as mock_run:
        detect_external_tool(
            "test", "tool", DetectionContext(configured_paths={"tool": "/custom/tool"})
        )

    assert mock_run.call_args[0][0][0] == "/custom/tool"


def test_detect_external_tool_no_shell() -> None:
    with patch("subprocess.run", return_value=_completed(stdout="v1")) as mock_run:
        detect_external_tool("test", "tool", DetectionContext())

    assert mock_run.call_args.kwargs["shell"] is False


def test_detect_external_tool_evidence_truncated() -> None:
    with patch("subprocess.run", return_value=_completed(stdout="x" * 5000)):
        record = detect_external_tool("test", "tool", DetectionContext())

    assert len(record.evidence) <= 2000


# -- adapter detection --------------------------------------------------------


def test_tflite_adapter_detection_does_not_crash() -> None:
    from tinyml.adapters.runtime.tflite_micro import TfliteMicroAdapter

    record = TfliteMicroAdapter().detect_installation(DetectionContext())

    assert record.runtime_id == "tflite-micro"
    assert record.status in (
        RuntimeInstallationStatus.AVAILABLE,
        RuntimeInstallationStatus.NOT_INSTALLED,
    )


def test_native_c_adapter_always_available() -> None:
    from tinyml.adapters.runtime.native_c import NativeCAdapter

    record = NativeCAdapter().detect_installation(DetectionContext())

    assert record.status == RuntimeInstallationStatus.AVAILABLE
