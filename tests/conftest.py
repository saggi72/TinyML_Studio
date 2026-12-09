"""Shared pytest fixtures."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# GUI tests must run headless on CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def data_dir(tmp_path: Path) -> Path:
    """Isolated application data directory."""
    return tmp_path / "appdata"


@pytest.fixture()
def project_dir(tmp_path: Path) -> Path:
    """Isolated project directory."""
    return tmp_path / "projects" / "demo_project"
