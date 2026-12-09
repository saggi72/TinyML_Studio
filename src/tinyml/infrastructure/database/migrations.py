"""Minimal, explicit and testable database migration runner.

Design:

- Migrations are ordered, named steps. Each step is idempotent (``checkfirst=True``) so a
  partially applied migration can be safely re-run — required because SQLite DDL may
  auto-commit before a failure.
- The applied version is stored in ``app_metadata`` under ``schema_version``.
- A fresh database runs every migration; a Phase 01 database (version 1) runs only the
  newer ones; an up-to-date database is a no-op.
- A file backup is taken before upgrading an existing database file.
"""

from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tinyml.core.exceptions import DatabaseError
from tinyml.infrastructure.database.models import (
    AppMetadataRecord,
    ArchitectureRecord,
    BenchmarkMeasurementRow,
    BenchmarkRunRow,
    BoardRecord,
    BuildRecordRow,
    ChipRecord,
    CompatibilityCheckResultRecord,
    CompatibilityReportRecord,
    DatasetRecord,
    DatasetVersionRecord,
    DeploymentContractRecord,
    DeviceSessionRow,
    FamilyRecord,
    HardwareObservationRow,
    ModelArtifactRecord,
    ModelValidationRecord,
    ModelVersionRecord,
    PostprocessingContractRecord,
    PreprocessingContractRecord,
    RunArtifactRecord,
    RunMetricRecord,
    RunParamRecord,
    RuntimeDescriptorRecord,
    RuntimeInstallationRecordRow,
    TargetRecord,
    TaskRecord,
    TrainingRunRecord,
)

logger = logging.getLogger("tinyml.database.migrations")

SCHEMA_VERSION_KEY = "schema_version"


@dataclass(frozen=True)
class Migration:
    """One ordered migration step."""

    version: int
    name: str
    apply: Callable[[Engine], None]


def _create_phase01_tables(engine: Engine) -> None:
    """Migration 1: Phase 01 tables (app_metadata, tasks)."""
    AppMetadataRecord.__table__.create(engine, checkfirst=True)
    TaskRecord.__table__.create(engine, checkfirst=True)


def _create_dataset_tables(engine: Engine) -> None:
    """Migration 2: dataset tables."""
    DatasetRecord.__table__.create(engine, checkfirst=True)
    DatasetVersionRecord.__table__.create(engine, checkfirst=True)


def _create_hardware_hierarchy_tables(engine: Engine) -> None:
    """Migration 3: hardware hierarchy tables (ADP-M01)."""
    ArchitectureRecord.__table__.create(engine, checkfirst=True)
    FamilyRecord.__table__.create(engine, checkfirst=True)
    ChipRecord.__table__.create(engine, checkfirst=True)
    BoardRecord.__table__.create(engine, checkfirst=True)
    TargetRecord.__table__.create(engine, checkfirst=True)


def _create_model_artifact_tables(engine: Engine) -> None:
    """Migration 4: model artifact tables (ADP-M02)."""
    ModelArtifactRecord.__table__.create(engine, checkfirst=True)
    ModelVersionRecord.__table__.create(engine, checkfirst=True)
    PreprocessingContractRecord.__table__.create(engine, checkfirst=True)
    PostprocessingContractRecord.__table__.create(engine, checkfirst=True)
    DeploymentContractRecord.__table__.create(engine, checkfirst=True)
    ModelValidationRecord.__table__.create(engine, checkfirst=True)


def _create_runtime_tables(engine: Engine) -> None:
    """Migration 5: runtime adapter framework tables (ADP-M03)."""
    RuntimeDescriptorRecord.__table__.create(engine, checkfirst=True)
    RuntimeInstallationRecordRow.__table__.create(engine, checkfirst=True)
    CompatibilityReportRecord.__table__.create(engine, checkfirst=True)
    CompatibilityCheckResultRecord.__table__.create(engine, checkfirst=True)


def _create_experiment_tables(engine: Engine) -> None:
    """Migration 6: experiment tracking tables (VS1-A, Phase 08 subset)."""
    TrainingRunRecord.__table__.create(engine, checkfirst=True)
    RunParamRecord.__table__.create(engine, checkfirst=True)
    RunMetricRecord.__table__.create(engine, checkfirst=True)
    RunArtifactRecord.__table__.create(engine, checkfirst=True)


def _create_firmware_tables(engine: Engine) -> None:
    """Migration 7: firmware build and benchmark tables (VS1-B)."""
    BuildRecordRow.__table__.create(engine, checkfirst=True)
    DeviceSessionRow.__table__.create(engine, checkfirst=True)
    HardwareObservationRow.__table__.create(engine, checkfirst=True)
    BenchmarkRunRow.__table__.create(engine, checkfirst=True)
    BenchmarkMeasurementRow.__table__.create(engine, checkfirst=True)


MIGRATIONS: tuple[Migration, ...] = (
    Migration(version=1, name="phase01_core_tables", apply=_create_phase01_tables),
    Migration(version=2, name="dataset_tables", apply=_create_dataset_tables),
    Migration(version=3, name="hardware_hierarchy_tables", apply=_create_hardware_hierarchy_tables),
    Migration(version=4, name="model_artifact_tables", apply=_create_model_artifact_tables),
    Migration(version=5, name="runtime_tables", apply=_create_runtime_tables),
    Migration(version=6, name="experiment_tables", apply=_create_experiment_tables),
    Migration(version=7, name="firmware_tables", apply=_create_firmware_tables),
)

LATEST_SCHEMA_VERSION = MIGRATIONS[-1].version


def get_current_version(engine: Engine) -> int:
    """Return the recorded schema version, or 0 when the database is fresh."""
    inspector = inspect(engine)
    if not inspector.has_table(AppMetadataRecord.__tablename__):
        return 0
    with Session(engine) as session:
        record = session.get(AppMetadataRecord, SCHEMA_VERSION_KEY)
        if record is None:
            return 0
        try:
            return int(record.value)
        except (TypeError, ValueError) as exc:
            raise DatabaseError(
                f"Invalid recorded schema version: {record.value!r}",
                code="DATABASE_SCHEMA_INVALID",
            ) from exc


def _backup_database(engine: Engine) -> Path | None:
    """Copy the database file before upgrading. Returns the backup path, if any."""
    database = engine.url.database
    if not database or database == ":memory:":
        return None
    source = Path(database)
    if not source.is_file():
        return None
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    backup = source.with_name(f"{source.name}.backup-{stamp}")
    try:
        shutil.copy2(source, backup)
    except OSError as exc:
        raise DatabaseError(
            f"Failed to back up database before migration: {source}",
            code="DATABASE_BACKUP_ERROR",
            context={"error": str(exc)},
        ) from exc
    return backup


def run_migrations(engine: Engine) -> int:
    """Apply all pending migrations in order. Returns the resulting schema version."""
    current = get_current_version(engine)
    if current > LATEST_SCHEMA_VERSION:
        raise DatabaseError(
            f"Database schema version {current} is newer than this build supports "
            f"({LATEST_SCHEMA_VERSION})",
            code="DATABASE_SCHEMA_TOO_NEW",
            context={"current": current, "supported": LATEST_SCHEMA_VERSION},
        )

    pending = [m for m in MIGRATIONS if m.version > current]
    if not pending:
        logger.debug("Database schema is up to date (version %d)", current)
        return current

    if current > 0:
        backup = _backup_database(engine)
        if backup is not None:
            logger.info("Database backed up to %s before migration", backup)

    for migration in pending:
        logger.info("Applying migration %d: %s", migration.version, migration.name)
        try:
            migration.apply(engine)
        except Exception as exc:  # noqa: BLE001 - wrap as domain error
            raise DatabaseError(
                f"Migration {migration.version} ({migration.name}) failed",
                code="DATABASE_MIGRATION_ERROR",
                context={"version": migration.version, "error": str(exc)},
            ) from exc
        with Session(engine) as session:
            record = session.get(AppMetadataRecord, SCHEMA_VERSION_KEY)
            if record is None:
                session.add(
                    AppMetadataRecord(key=SCHEMA_VERSION_KEY, value=str(migration.version))
                )
            else:
                record.value = str(migration.version)
            session.commit()

    return get_current_version(engine)
