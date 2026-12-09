"""Unit tests for compatibility aggregation rules (ADP-M03).

Table-driven tests for every rule in the aggregation contract.
"""

from __future__ import annotations

import pytest

from tinyml.domain.runtime import (
    CheckId,
    CompatibilityCheckResult,
    CompatibilityStatus,
    aggregate_status,
)


def _check(check_id: CheckId, status: CompatibilityStatus) -> CompatibilityCheckResult:
    return CompatibilityCheckResult(check_id=check_id, status=status)


def _all_required(status: CompatibilityStatus) -> tuple[CompatibilityCheckResult, ...]:
    from tinyml.domain.runtime.status import REQUIRED_CHECKS

    return tuple(_check(c, status) for c in REQUIRED_CHECKS)


# -- rule 1: any UNSUPPORTED -> UNSUPPORTED -----------------------------------


def test_any_unsupported_gives_unsupported() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[0] = _check(CheckId.MODEL_FORMAT, CompatibilityStatus.UNSUPPORTED)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.UNSUPPORTED


def test_dependency_missing_keeps_own_status() -> None:
    """DEPENDENCY_MISSING is distinct from UNSUPPORTED (ADP-M03.1 C1)."""
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[1] = _check(CheckId.OPERATOR_COVERAGE, CompatibilityStatus.DEPENDENCY_MISSING)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.DEPENDENCY_MISSING


def test_not_implemented_keeps_own_status() -> None:
    """NOT_IMPLEMENTED is distinct from UNSUPPORTED (ADP-M03.1 C1)."""
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[2] = _check(CheckId.DTYPE_QUANTIZATION, CompatibilityStatus.NOT_IMPLEMENTED)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.NOT_IMPLEMENTED


def test_precedence_unsupported_beats_not_implemented() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[0] = _check(CheckId.MODEL_FORMAT, CompatibilityStatus.UNSUPPORTED)
    checks[1] = _check(CheckId.OPERATOR_COVERAGE, CompatibilityStatus.NOT_IMPLEMENTED)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.UNSUPPORTED


def test_precedence_not_implemented_beats_dependency_missing() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[0] = _check(CheckId.MODEL_FORMAT, CompatibilityStatus.NOT_IMPLEMENTED)
    checks[1] = _check(CheckId.OPERATOR_COVERAGE, CompatibilityStatus.DEPENDENCY_MISSING)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.NOT_IMPLEMENTED


def test_precedence_dependency_missing_beats_unknown() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[0] = _check(CheckId.MODEL_FORMAT, CompatibilityStatus.DEPENDENCY_MISSING)
    checks[1] = _check(CheckId.OPERATOR_COVERAGE, CompatibilityStatus.UNKNOWN)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.DEPENDENCY_MISSING


# -- rule 2: any UNKNOWN -> UNKNOWN -------------------------------------------


def test_any_unknown_gives_unknown() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[3] = _check(CheckId.ARCHITECTURE_FEATURES, CompatibilityStatus.UNKNOWN)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.UNKNOWN


def test_unknown_never_upgraded_to_supported() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[0] = _check(CheckId.MODEL_FORMAT, CompatibilityStatus.UNKNOWN)

    result = aggregate_status(tuple(checks))

    assert result != CompatibilityStatus.SUPPORTED
    assert result == CompatibilityStatus.UNKNOWN


# -- rule 3: NOT_VERIFIED -----------------------------------------------------


def test_any_not_verified_gives_not_verified() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[4] = _check(CheckId.TOOLCHAIN, CompatibilityStatus.NOT_VERIFIED)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.NOT_VERIFIED


def test_not_verified_never_upgraded_to_supported() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[5] = _check(CheckId.EXECUTION_MODEL, CompatibilityStatus.NOT_VERIFIED)

    assert aggregate_status(tuple(checks)) != CompatibilityStatus.SUPPORTED


# -- rule 4: all supported ----------------------------------------------------


def test_all_supported_gives_supported() -> None:
    assert aggregate_status(_all_required(CompatibilityStatus.SUPPORTED)) == (
        CompatibilityStatus.SUPPORTED
    )


# -- precedence ---------------------------------------------------------------


def test_unsupported_beats_unknown() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[0] = _check(CheckId.MODEL_FORMAT, CompatibilityStatus.UNSUPPORTED)
    checks[1] = _check(CheckId.OPERATOR_COVERAGE, CompatibilityStatus.UNKNOWN)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.UNSUPPORTED


def test_unknown_beats_not_verified() -> None:
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks[0] = _check(CheckId.MODEL_FORMAT, CompatibilityStatus.UNKNOWN)
    checks[1] = _check(CheckId.OPERATOR_COVERAGE, CompatibilityStatus.NOT_VERIFIED)

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.UNKNOWN


def test_non_required_checks_do_not_block() -> None:
    """INSTALLATION and RESOURCE_PRECHECK are informational."""
    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks.append(_check(CheckId.INSTALLATION, CompatibilityStatus.UNSUPPORTED))
    checks.append(_check(CheckId.RESOURCE_PRECHECK, CompatibilityStatus.UNKNOWN))

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.SUPPORTED


def test_empty_checks_gives_unknown() -> None:
    assert aggregate_status(()) == CompatibilityStatus.UNKNOWN


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ((CompatibilityStatus.SUPPORTED,) * 7, CompatibilityStatus.SUPPORTED),
        ((CompatibilityStatus.UNSUPPORTED,) + (CompatibilityStatus.SUPPORTED,) * 6,
         CompatibilityStatus.UNSUPPORTED),
        ((CompatibilityStatus.UNKNOWN,) + (CompatibilityStatus.SUPPORTED,) * 6,
         CompatibilityStatus.UNKNOWN),
        ((CompatibilityStatus.NOT_VERIFIED,) + (CompatibilityStatus.SUPPORTED,) * 6,
         CompatibilityStatus.NOT_VERIFIED),
    ],
)
def test_aggregation_table(statuses, expected) -> None:  # noqa: ANN001
    from tinyml.domain.runtime.status import REQUIRED_CHECKS

    checks = tuple(
        _check(check_id, status) for check_id, status in zip(REQUIRED_CHECKS, statuses, strict=True)
    )

    assert aggregate_status(checks) == expected


# -- ADP-M03.1 C1: installation is informational ------------------------------


def test_installation_check_never_affects_aggregation() -> None:
    """Installation status is informational; a NOT_INSTALLED runtime still evaluates."""
    from tinyml.domain.runtime import RuntimeInstallationStatus

    checks = list(_all_required(CompatibilityStatus.SUPPORTED))
    checks.append(
        CompatibilityCheckResult(
            check_id=CheckId.INSTALLATION,
            status=CompatibilityStatus.UNSUPPORTED,
            details={"installation_status": RuntimeInstallationStatus.NOT_INSTALLED.value},
        )
    )

    assert aggregate_status(tuple(checks)) == CompatibilityStatus.SUPPORTED


def test_generator_version_bumped() -> None:
    """ADP-M03.1 bumps the generator version so old reports stay identifiable."""
    from tinyml.domain.runtime import CompatibilityReport

    assert CompatibilityReport.__dataclass_fields__["generator_version"].default == "adp-m03.1"


def test_old_report_remains_readable() -> None:
    """A report stored with the old generator version must still deserialize."""
    from tinyml.domain.runtime import CompatibilityReport

    old_payload = {
        "report_id": "old-report",
        "model_id": "m1",
        "model_version": 1,
        "artifact_format": "CUSTOM_MANIFEST",
        "artifact_version_id": "v1",
        "artifact_checksum": "abc",
        "target_profile_id": "t1",
        "runtime_id": "r1",
        "runtime_descriptor_version": 1,
        "checks": [],
        "overall_status": "UNSUPPORTED",
        "generator_version": "adp-m03",
        "created_at": "2026-12-09T00:00:00+00:00",
    }

    report = CompatibilityReport.from_dict(old_payload)

    assert report.generator_version == "adp-m03"
    assert report.overall_status.value == "UNSUPPORTED"
