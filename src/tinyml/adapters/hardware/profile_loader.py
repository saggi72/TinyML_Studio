"""Hardware profile file loader (YAML/JSON)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from tinyml.core.exceptions import HardwareProfileError
from tinyml.domain.hardware.profile import HardwareProfile

PROFILE_SUFFIXES = (".yaml", ".yml", ".json")


class HardwareProfileLoader:
    """Loads and validates hardware profile files."""

    def load(self, path: Path) -> HardwareProfile:
        if not path.is_file():
            raise HardwareProfileError(
                f"Hardware profile not found: {path}",
                code="PROFILE_NOT_FOUND",
            )
        try:
            text = path.read_text(encoding="utf-8")
            data: Any = json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)
        except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
            raise HardwareProfileError(
                f"Cannot parse hardware profile: {path}",
                code="PROFILE_PARSE_ERROR",
                context={"error": str(exc)},
            ) from exc

        if not isinstance(data, dict):
            raise HardwareProfileError(
                f"Hardware profile root must be a mapping: {path}",
                code="PROFILE_INVALID",
            )
        try:
            return HardwareProfile.from_dict(data)
        except (KeyError, ValueError, TypeError, ValidationError) as exc:
            raise HardwareProfileError(
                f"Invalid hardware profile: {path}",
                code="PROFILE_INVALID",
                context={"error": str(exc)},
            ) from exc

    def load_directory(self, directory: Path) -> list[HardwareProfile]:
        """Load all profile files in ``directory`` (non-recursive, sorted by name)."""
        if not directory.is_dir():
            raise HardwareProfileError(
                f"Hardware profile directory not found: {directory}",
                code="PROFILE_DIRECTORY_NOT_FOUND",
            )
        profiles: list[HardwareProfile] = []
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix.lower() in PROFILE_SUFFIXES:
                profiles.append(self.load(path))
        return profiles
