"""BuildProfile: data-driven firmware build configuration (VS1-B).

Every claim carries a ``source`` and a ``verification_state``. Unknown values stay
``UNKNOWN``; a build that needs an unknown value is refused unless the user passes an
explicit override recorded as ``USER_DECLARED``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from tinyml.core.exceptions import TinyMLException
from tinyml.domain.hardware.profile import VerificationStatus

BUILD_PROFILE_SCHEMA_VERSION = 1


class BuildProfileError(TinyMLException):
    """Build profile validation or resolution failure."""

    default_code = "BUILD_PROFILE_ERROR"


class ValueSource(StrEnum):
    """Where a build value came from."""

    PROFILE = "PROFILE"
    USER_DECLARED = "USER_DECLARED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class BuildValue:
    """One build setting with provenance."""

    value: str | None
    source: str = "unknown"
    verification_state: VerificationStatus = VerificationStatus.UNKNOWN
    origin: ValueSource = ValueSource.PROFILE

    @property
    def is_usable(self) -> bool:
        return self.value is not None and self.origin != ValueSource.UNKNOWN

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "source": self.source,
            "verification_state": self.verification_state.value,
            "origin": self.origin.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> BuildValue:
        data = data or {}
        return cls(
            value=data.get("value"),
            source=data.get("source", "unknown"),
            verification_state=VerificationStatus(
                data.get("verification_state", VerificationStatus.UNKNOWN.value)
            ),
            origin=ValueSource(data.get("origin", ValueSource.PROFILE.value)),
        )


@dataclass(frozen=True)
class MemoryRegion:
    """One memory region from the linker script."""

    name: str
    origin: int
    length: int
    source: str = "unknown"
    verification_state: VerificationStatus = VerificationStatus.UNKNOWN

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "origin": self.origin,
            "length": self.length,
            "source": self.source,
            "verification_state": self.verification_state.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MemoryRegion:
        return cls(
            name=data["name"],
            origin=int(data["origin"]),
            length=int(data["length"]),
            source=data.get("source", "unknown"),
            verification_state=VerificationStatus(
                data.get("verification_state", VerificationStatus.UNKNOWN.value)
            ),
        )


#: Top-level keys allowed in a build profile document.
ALLOWED_BUILD_PROFILE_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "profile_id",
        "target_profile_id",
        "cpu_flags",
        "defines",
        "memory_regions",
        "clock_options",
        "compiler_warnings",
        "source",
        "verification_state",
    }
)


@dataclass
class BuildProfile:
    """Firmware build configuration for one target."""

    profile_id: str
    target_profile_id: str
    cpu_flags: dict[str, BuildValue] = field(default_factory=dict)
    defines: tuple[str, ...] = ()
    memory_regions: tuple[MemoryRegion, ...] = ()
    clock_options: dict[str, BuildValue] = field(default_factory=dict)
    compiler_warnings: tuple[str, ...] = (
        "-Wall",
        "-Wextra",
        "-Werror",
        "-Wdouble-promotion",
        "-Wfloat-conversion",
    )
    schema_version: int = BUILD_PROFILE_SCHEMA_VERSION
    source: str = "unknown"
    verification_state: VerificationStatus = VerificationStatus.UNKNOWN

    def __post_init__(self) -> None:
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise BuildProfileError(
                "BuildProfile requires a non-empty profile_id",
                code="BUILD_PROFILE_INVALID",
            )
        if not isinstance(self.target_profile_id, str) or not self.target_profile_id.strip():
            raise BuildProfileError(
                "BuildProfile requires a non-empty target_profile_id",
                code="BUILD_PROFILE_INVALID",
            )
        if self.schema_version != BUILD_PROFILE_SCHEMA_VERSION:
            raise BuildProfileError(
                f"Unsupported build profile schema version: {self.schema_version}",
                code="BUILD_PROFILE_SCHEMA_UNSUPPORTED",
                context={"supported": BUILD_PROFILE_SCHEMA_VERSION},
            )
        if "-ffast-math" in self.compiler_warnings:
            raise BuildProfileError(
                "-ffast-math is forbidden: it breaks float parity",
                code="BUILD_PROFILE_INVALID",
            )

    # -- resolution -------------------------------------------------------

    def resolve_cpu_flags(self, overrides: dict[str, str] | None = None) -> dict[str, str]:
        """Return usable CPU flags, refusing unknown required values."""
        overrides = overrides or {}
        resolved: dict[str, str] = {}
        for name, build_value in self.cpu_flags.items():
            if name in overrides:
                resolved[name] = overrides[name]
                continue
            if not build_value.is_usable:
                raise BuildProfileError(
                    f"CPU flag {name!r} is UNKNOWN and no override was given",
                    code="BUILD_PROFILE_UNKNOWN_VALUE",
                    context={"flag": name},
                )
            resolved[name] = build_value.value  # type: ignore[assignment]
        return resolved

    def resolve_clock(self, name: str, overrides: dict[str, str] | None = None) -> str:
        overrides = overrides or {}
        if name in overrides:
            return overrides[name]
        build_value = self.clock_options.get(name)
        if build_value is None or not build_value.is_usable:
            raise BuildProfileError(
                f"Clock option {name!r} is UNKNOWN and no override was given",
                code="BUILD_PROFILE_UNKNOWN_VALUE",
                context={"clock": name},
            )
        return build_value.value  # type: ignore[return-value]

    def profile_hash(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    # -- serialization ----------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "profile_id": self.profile_id,
            "target_profile_id": self.target_profile_id,
            "cpu_flags": {k: v.to_dict() for k, v in self.cpu_flags.items()},
            "defines": list(self.defines),
            "memory_regions": [r.to_dict() for r in self.memory_regions],
            "clock_options": {k: v.to_dict() for k, v in self.clock_options.items()},
            "compiler_warnings": list(self.compiler_warnings),
            "source": self.source,
            "verification_state": self.verification_state.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BuildProfile:
        if not isinstance(data, dict):
            raise BuildProfileError(
                "Build profile root must be a mapping",
                code="BUILD_PROFILE_INVALID",
            )
        unknown = set(data) - ALLOWED_BUILD_PROFILE_KEYS
        if unknown:
            raise BuildProfileError(
                f"Unknown build profile keys: {', '.join(sorted(unknown))}",
                code="BUILD_PROFILE_UNKNOWN_KEYS",
                context={"unknown": sorted(unknown)},
            )
        return cls(
            schema_version=int(data.get("schema_version", BUILD_PROFILE_SCHEMA_VERSION)),
            profile_id=data["profile_id"],
            target_profile_id=data["target_profile_id"],
            cpu_flags={
                k: BuildValue.from_dict(v) for k, v in data.get("cpu_flags", {}).items()
            },
            defines=tuple(data.get("defines", [])),
            memory_regions=tuple(
                MemoryRegion.from_dict(r) for r in data.get("memory_regions", [])
            ),
            clock_options={
                k: BuildValue.from_dict(v) for k, v in data.get("clock_options", {}).items()
            },
            compiler_warnings=tuple(
                data.get(
                    "compiler_warnings",
                    (
                        "-Wall",
                        "-Wextra",
                        "-Werror",
                        "-Wdouble-promotion",
                        "-Wfloat-conversion",
                    ),
                )
            ),
            source=data.get("source", "unknown"),
            verification_state=VerificationStatus(
                data.get("verification_state", VerificationStatus.UNKNOWN.value)
            ),
        )

    @classmethod
    def from_yaml(cls, text: str) -> BuildProfile:
        import yaml

        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise BuildProfileError(
                "Invalid build profile YAML",
                code="BUILD_PROFILE_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc
        return cls.from_dict(data)
