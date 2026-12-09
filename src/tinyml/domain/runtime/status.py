"""Runtime status enums and compatibility result types."""

from __future__ import annotations

from enum import StrEnum


class RuntimeInstallationStatus(StrEnum):
    """Whether a runtime is installed and usable on this machine."""

    AVAILABLE = "AVAILABLE"
    NOT_INSTALLED = "NOT_INSTALLED"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    VERSION_UNSUPPORTED = "VERSION_UNSUPPORTED"
    UNKNOWN = "UNKNOWN"


class CompatibilityStatus(StrEnum):
    """Outcome of one compatibility check or an aggregated report."""

    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    UNKNOWN = "UNKNOWN"
    NOT_VERIFIED = "NOT_VERIFIED"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


class CheckId(StrEnum):
    """Deterministic compatibility check identifiers, in evaluation order."""

    MODEL_FORMAT = "MODEL_FORMAT"
    OPERATOR_COVERAGE = "OPERATOR_COVERAGE"
    DTYPE_QUANTIZATION = "DTYPE_QUANTIZATION"
    ARCHITECTURE_FEATURES = "ARCHITECTURE_FEATURES"
    TOOLCHAIN = "TOOLCHAIN"
    EXECUTION_MODEL = "EXECUTION_MODEL"
    STORAGE_MODE = "STORAGE_MODE"
    RESOURCE_PRECHECK = "RESOURCE_PRECHECK"
    INSTALLATION = "INSTALLATION"


#: Checks that must pass for an overall SUPPORTED verdict.
REQUIRED_CHECKS: tuple[CheckId, ...] = (
    CheckId.MODEL_FORMAT,
    CheckId.OPERATOR_COVERAGE,
    CheckId.DTYPE_QUANTIZATION,
    CheckId.ARCHITECTURE_FEATURES,
    CheckId.TOOLCHAIN,
    CheckId.EXECUTION_MODEL,
    CheckId.STORAGE_MODE,
)
