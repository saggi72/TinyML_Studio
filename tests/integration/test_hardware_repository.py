"""Integration tests for the SQLite hardware hierarchy repository (ADP-M01)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.core.exceptions import HardwareHierarchyError
from tinyml.domain.hardware import (
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    CpuCapabilities,
    Evidence,
    EvidenceBundle,
    FamilyProfile,
    MemoryCapabilities,
    TargetProfile,
    TargetType,
    VerificationStatus,
)
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.repositories.hardware_repository import SqliteHardwareRepository


@pytest.fixture()
def repository(tmp_path: Path):
    database = Database(tmp_path / "hw.db")
    database.initialize()
    yield SqliteHardwareRepository(database)
    database.dispose()


def _architecture() -> ArchitectureProfile:
    return ArchitectureProfile(
        architecture_id="arm-cortex-m4",
        name="ARM Cortex-M4",
        instruction_set="ARMv7E-M",
        word_size_bits=32,
        verification_status=VerificationStatus.VERIFIED,
    )


def _family() -> FamilyProfile:
    return FamilyProfile(family_id="stm32f4", name="STM32F4", architecture_id="arm-cortex-m4")


def _chip() -> ChipProfile:
    return ChipProfile(
        chip_id="stm32f407vg",
        manufacturer="STMicroelectronics",
        family_id="stm32f4",
        architecture_id="arm-cortex-m4",
        part_number="STM32F407VGT6",
        cpu=CpuCapabilities(frequency_hz=168_000_000, fpu=True),
        memory=MemoryCapabilities(internal_ram_bytes=196_608, internal_flash_bytes=1_048_576),
    )


def _board() -> BoardProfile:
    return BoardProfile(
        board_id="stm32f407-discovery",
        manufacturer="STMicroelectronics",
        name="STM32F407 Discovery",
        chip_id="stm32f407vg",
    )


def _target() -> TargetProfile:
    return TargetProfile(
        target_id="stm32f407-discovery-target",
        name="STM32F407 Discovery Target",
        target_type=TargetType.MCU,
        architecture_id="arm-cortex-m4",
        family_id="stm32f4",
        chip_id="stm32f407vg",
        board_id="stm32f407-discovery",
    )


# -- architecture -------------------------------------------------------------


def test_architecture_crud(repository: SqliteHardwareRepository) -> None:
    profile = _architecture()

    repository.save_architecture(profile)
    loaded = repository.get_architecture("arm-cortex-m4")

    assert loaded == profile
    assert len(repository.list_architectures()) == 1

    repository.delete_architecture("arm-cortex-m4")
    with pytest.raises(HardwareHierarchyError, match="not found"):
        repository.get_architecture("arm-cortex-m4")


def test_architecture_update(repository: SqliteHardwareRepository) -> None:
    profile = _architecture()
    repository.save_architecture(profile)
    profile.name = "ARM Cortex-M4F"

    repository.save_architecture(profile)

    assert repository.get_architecture("arm-cortex-m4").name == "ARM Cortex-M4F"
    assert len(repository.list_architectures()) == 1


# -- family -------------------------------------------------------------------


def test_family_crud_and_filter(repository: SqliteHardwareRepository) -> None:
    repository.save_family(_family())
    repository.save_family(
        FamilyProfile(family_id="esp32s3", name="ESP32-S3", architecture_id="xtensa-lx7")
    )

    assert len(repository.list_families()) == 2
    assert len(repository.list_families(architecture_id="arm-cortex-m4")) == 1


# -- chip ---------------------------------------------------------------------


def test_chip_roundtrip_preserves_capabilities(repository: SqliteHardwareRepository) -> None:
    chip = _chip()

    repository.save_chip(chip)
    loaded = repository.get_chip("stm32f407vg")

    assert loaded == chip
    assert loaded.cpu.frequency_hz == 168_000_000
    assert loaded.memory.internal_ram_bytes == 196_608


def test_chip_filter_by_family(repository: SqliteHardwareRepository) -> None:
    repository.save_chip(_chip())

    assert len(repository.list_chips(family_id="stm32f4")) == 1
    assert len(repository.list_chips(family_id="other")) == 0


# -- board --------------------------------------------------------------------


def test_board_crud(repository: SqliteHardwareRepository) -> None:
    repository.save_board(_board())

    assert repository.get_board("stm32f407-discovery").name == "STM32F407 Discovery"
    assert len(repository.list_boards(chip_id="stm32f407vg")) == 1


# -- target -------------------------------------------------------------------


def test_target_crud(repository: SqliteHardwareRepository) -> None:
    repository.save_target(_target())

    loaded = repository.get_target("stm32f407-discovery-target")

    assert loaded.board_id == "stm32f407-discovery"
    assert len(repository.list_targets(chip_id="stm32f407vg")) == 1


# -- evidence -----------------------------------------------------------------


def test_evidence_persisted(repository: SqliteHardwareRepository) -> None:
    profile = _architecture()
    bundle = EvidenceBundle()
    bundle.add(
        Evidence(
            source_type="datasheet",
            source_name="DS8626",
            document_version="Rev 12",
            page_or_section="Table 2",
        )
    )
    profile.evidence = bundle

    repository.save_architecture(profile)
    loaded = repository.get_architecture("arm-cortex-m4")

    assert len(loaded.evidence.entries) == 1
    assert loaded.evidence.entries[0].document_version == "Rev 12"


# -- errors -------------------------------------------------------------------


def test_missing_records_raise(repository: SqliteHardwareRepository) -> None:
    for kind in ("architecture", "family", "chip", "board", "target"):
        with pytest.raises(HardwareHierarchyError, match="not found"):
            getattr(repository, f"get_{kind}")("missing")


def test_delete_missing_raises(repository: SqliteHardwareRepository) -> None:
    with pytest.raises(HardwareHierarchyError, match="not found"):
        repository.delete_chip("missing")


# -- migration ----------------------------------------------------------------


def test_migration_creates_hardware_tables(tmp_path: Path) -> None:
    from sqlalchemy import inspect

    database = Database(tmp_path / "mig.db")
    database.initialize()

    tables = set(inspect(database.engine).get_table_names())

    assert {
        "hw_architectures",
        "hw_families",
        "hw_chips",
        "hw_boards",
        "hw_targets",
    } <= tables
    database.dispose()


def test_existing_database_upgrades(tmp_path: Path) -> None:
    """A version-2 database (Phase 01 + datasets) upgrades to the latest version."""
    from sqlalchemy.orm import Session

    from tinyml.infrastructure.database.migrations import (
        LATEST_SCHEMA_VERSION,
        SCHEMA_VERSION_KEY,
        get_current_version,
    )
    from tinyml.infrastructure.database.models import (
        AppMetadataRecord,
        DatasetRecord,
        DatasetVersionRecord,
        TaskRecord,
    )

    database = Database(tmp_path / "v2.db")
    AppMetadataRecord.__table__.create(database.engine, checkfirst=True)
    TaskRecord.__table__.create(database.engine, checkfirst=True)
    DatasetRecord.__table__.create(database.engine, checkfirst=True)
    DatasetVersionRecord.__table__.create(database.engine, checkfirst=True)
    with Session(database.engine) as session:
        session.add(AppMetadataRecord(key=SCHEMA_VERSION_KEY, value="2"))
        session.commit()

    assert get_current_version(database.engine) == 2

    database.initialize()

    assert get_current_version(database.engine) == LATEST_SCHEMA_VERSION
    database.dispose()
