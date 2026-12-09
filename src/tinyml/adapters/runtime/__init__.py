"""Runtime adapters (ADP-M03)."""

from tinyml.adapters.runtime.detection import detect_external_tool, detect_python_package
from tinyml.adapters.runtime.native_c import NativeCAdapter
from tinyml.adapters.runtime.tflite_micro import TfliteMicroAdapter

__all__ = [
    "NativeCAdapter",
    "TfliteMicroAdapter",
    "detect_external_tool",
    "detect_python_package",
]
