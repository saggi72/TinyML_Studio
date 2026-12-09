"""Deployment result value objects."""

from __future__ import annotations

from enum import StrEnum


class CompatibilityStatus(StrEnum):
    """Compatibility outcome for a deployment request."""

    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    NOT_VERIFIED = "NOT_VERIFIED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
