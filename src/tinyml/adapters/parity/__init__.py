"""Host parity harness (VS1-A)."""

from tinyml.adapters.parity.harness import (
    FEATURE_TOLERANCES,
    MISMATCH_MARGIN_EPSILON,
    DependencyMissingError,
    FeatureParity,
    ParityError,
    ParityReport,
    find_host_compiler,
    run_parity,
    write_parity_report,
)

__all__ = [
    "FEATURE_TOLERANCES",
    "MISMATCH_MARGIN_EPSILON",
    "DependencyMissingError",
    "FeatureParity",
    "ParityError",
    "ParityReport",
    "find_host_compiler",
    "run_parity",
    "write_parity_report",
]
