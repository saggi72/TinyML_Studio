"""Check toolchain detection (VS1-B)."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from tinyml.adapters.firmware.toolchain import detect_toolchain  # noqa: E402

tools = detect_toolchain()
for name, info in tools.items():
    status = "OK" if info.available else "MISSING"
    print(f"{name}: {status} {info.version or ''}".strip())
