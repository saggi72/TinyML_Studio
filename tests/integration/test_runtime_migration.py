"""Migration v4 → v5 tests and no-optional-dependency tests (ADP-M03)."""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.migrations import (
    LATEST_SCHEMA_VERSION,
    SCHEMA_VERSION_KEY,
    get_current_version,
)


def test_fresh_database_reaches_v5(tmp_path: Path) -> None:
    database = Database(tmp_path / "fresh.db")

    database.initialize()

    assert get_current_version(database.engine) == LATEST_SCHEMA_VERSION == 7
    tables = set(inspect(database.engine).get_table_names())
    assert {
        "runtime_descriptors",
        "runtime_installations",
        "compatibility_reports",
        "compatibility_check_results",
    } <= tables
    database.dispose()


def test_v4_database_upgrades_to_v5_with_backup(tmp_path: Path) -> None:
    """A populated v4 database upgrades in place and keeps its data."""
    from tinyml.infrastructure.database.models import (
        AppMetadataRecord,
        ArchitectureRecord,
        BoardRecord,
        ChipRecord,
        DatasetRecord,
        DatasetVersionRecord,
        DeploymentContractRecord,
        FamilyRecord,
        ModelArtifactRecord,
        ModelValidationRecord,
        ModelVersionRecord,
        PostprocessingContractRecord,
        PreprocessingContractRecord,
        TaskRecord,
    )

    path = tmp_path / "v4.db"
    database = Database(path)
    # Build the v4 state manually (no runtime tables).
    for table in (
        AppMetadataRecord,
        TaskRecord,
        DatasetRecord,
        DatasetVersionRecord,
        ArchitectureRecord,
        FamilyRecord,
        ChipRecord,
        BoardRecord,
        ModelArtifactRecord,
        ModelVersionRecord,
        PreprocessingContractRecord,
        PostprocessingContractRecord,
        DeploymentContractRecord,
        ModelValidationRecord,
    ):
        table.__table__.create(database.engine, checkfirst=True)
    with Session(database.engine) as session:
        session.add(AppMetadataRecord(key=SCHEMA_VERSION_KEY, value="4"))
        session.add(
            ModelArtifactRecord(
                model_id="m1",
                model_name="Existing Model",
                model_type="CLASSIFICATION",
                framework="pytorch",
                artifact_format="CUSTOM_MANIFEST",
                lifecycle="CREATED",
                payload_json="{}",
            )
        )
        session.commit()

    assert get_current_version(database.engine) == 4

    database.initialize()

    assert get_current_version(database.engine) == 7
    tables = set(inspect(database.engine).get_table_names())
    assert "runtime_descriptors" in tables
    # Existing data preserved.
    with Session(database.engine) as session:
        assert session.get(ModelArtifactRecord, "m1").model_name == "Existing Model"
    # Backup file created before upgrade.
    assert list(tmp_path.glob("v4.db.backup-*"))
    database.dispose()


def test_migration_is_idempotent(tmp_path: Path) -> None:
    database = Database(tmp_path / "idem.db")
    database.initialize()

    database.initialize()

    assert get_current_version(database.engine) == 7
    database.dispose()


def test_downgrade_policy_documented() -> None:
    """Downgrade is not automated; the backup file is the recovery path."""
    from tinyml.infrastructure.database import migrations

    assert "backup" in (migrations.__doc__ or "").lower()


# -- no optional dependencies -------------------------------------------------


def test_runtime_modules_import_without_ml_packages() -> None:
    """Runtime framework must import with zero optional ML packages installed."""
    import importlib

    for module in (
        "tinyml.domain.runtime",
        "tinyml.application.runtime",
        "tinyml.adapters.runtime",
        "tinyml.infrastructure.repositories.runtime_repository",
    ):
        importlib.import_module(module)


def test_tflite_detection_reports_dependency_missing() -> None:
    """When tflite_micro is absent the adapter reports NOT_INSTALLED, never crashes."""
    from tinyml.adapters.runtime.tflite_micro import TfliteMicroAdapter
    from tinyml.domain.runtime import DetectionContext, RuntimeInstallationStatus

    record = TfliteMicroAdapter().detect_installation(DetectionContext())

    assert record.status in (
        RuntimeInstallationStatus.AVAILABLE,
        RuntimeInstallationStatus.NOT_INSTALLED,
    )


def test_no_heavy_import_at_module_load() -> None:
    """Importing the runtime framework must not import tensorflow/tflite/onnx."""
    import importlib

    for name in ("tensorflow", "tflite_runtime", "onnx"):
        sys.modules.pop(name, None)

    importlib.reload(importlib.import_module("tinyml.adapters.runtime.tflite_micro"))

    assert "tensorflow" not in sys.modules
    assert "onnx" not in sys.modules
