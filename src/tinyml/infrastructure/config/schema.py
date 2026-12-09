"""Application configuration schemas (Pydantic).

Two independent configuration scopes live here:

- :class:`AppConfig` — application-wide settings (user data directory).
- :class:`ProjectConfig` — settings scoped to a single project (``<project>/config/``).

Dataset metadata is deliberately **not** part of either schema: it is an independent
domain concept with its own schema and lifecycle (Phase 02).
"""

from __future__ import annotations

from pydantic import BaseModel, Field

CONFIG_SCHEMA_VERSION = 1
PROJECT_CONFIG_SCHEMA_VERSION = 1


class LoggingSettings(BaseModel):
    """Logging-related configuration."""

    level: str = "INFO"
    console: bool = True
    max_bytes: int = Field(default=5 * 1024 * 1024, ge=1024)
    backup_count: int = Field(default=5, ge=1)


class UISettings(BaseModel):
    """GUI-related configuration."""

    window_width: int = Field(default=1280, ge=640)
    window_height: int = Field(default=800, ge=480)
    start_page: str = "home"


class AppConfig(BaseModel):
    """Top-level application configuration."""

    schema_version: int = CONFIG_SCHEMA_VERSION
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    ui: UISettings = Field(default_factory=UISettings)
    task_max_threads: int = Field(default=4, ge=1, le=64)


class ProjectConfig(BaseModel):
    """Configuration scoped to a single project.

    Stored in ``<project>/config/project_config.yaml``. Holds project-level defaults
    only; dataset, model and experiment metadata have their own domain schemas.
    """

    schema_version: int = PROJECT_CONFIG_SCHEMA_VERSION
    default_target_id: str | None = None
    default_runtime: str | None = None
    notes: str = ""
