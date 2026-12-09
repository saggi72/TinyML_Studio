"""SQLite hardware hierarchy repository (ADP-M01)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy import select

from tinyml.core.exceptions import HardwareHierarchyError
from tinyml.domain.hardware.hierarchy import (
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    FamilyProfile,
    TargetProfile,
)
from tinyml.domain.hardware.hierarchy_repository import HardwareHierarchyRepository
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.models import (
    ArchitectureRecord,
    BoardRecord,
    ChipRecord,
    FamilyRecord,
    TargetRecord,
)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class SqliteHardwareRepository(HardwareHierarchyRepository):
    """Hardware hierarchy repository backed by the application SQLite database."""

    def __init__(self, database: Database) -> None:
        self._database = database

    # -- architecture -----------------------------------------------------

    def save_architecture(self, profile: ArchitectureProfile) -> ArchitectureProfile:
        profile.updated_at = datetime.now(UTC)
        with self._database.session() as session:
            record = session.get(ArchitectureRecord, profile.architecture_id)
            payload = json.dumps(profile.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    ArchitectureRecord(
                        architecture_id=profile.architecture_id,
                        name=profile.name,
                        payload_json=payload,
                        schema_version=profile.schema_version,
                        verification_status=profile.verification_status.value,
                        created_at=profile.created_at,
                        updated_at=profile.updated_at,
                    )
                )
            else:
                record.name = profile.name
                record.payload_json = payload
                record.schema_version = profile.schema_version
                record.verification_status = profile.verification_status.value
                record.updated_at = profile.updated_at
        return profile

    def get_architecture(self, architecture_id: str) -> ArchitectureProfile:
        with self._database.session() as session:
            record = session.get(ArchitectureRecord, architecture_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Architecture not found: {architecture_id}",
                    code="HARDWARE_NOT_FOUND",
                    context={"architecture_id": architecture_id},
                )
            return ArchitectureProfile.from_dict(json.loads(record.payload_json))

    def list_architectures(self) -> list[ArchitectureProfile]:
        statement = select(ArchitectureRecord).order_by(
            ArchitectureRecord.created_at, ArchitectureRecord.architecture_id
        )
        with self._database.session() as session:
            return [
                ArchitectureProfile.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    def delete_architecture(self, architecture_id: str) -> None:
        with self._database.session() as session:
            record = session.get(ArchitectureRecord, architecture_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Architecture not found: {architecture_id}",
                    code="HARDWARE_NOT_FOUND",
                )
            session.delete(record)

    # -- family -----------------------------------------------------------

    def save_family(self, profile: FamilyProfile) -> FamilyProfile:
        profile.updated_at = datetime.now(UTC)
        with self._database.session() as session:
            record = session.get(FamilyRecord, profile.family_id)
            payload = json.dumps(profile.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    FamilyRecord(
                        family_id=profile.family_id,
                        name=profile.name,
                        architecture_id=profile.architecture_id,
                        parent_family_id=profile.parent_family_id,
                        payload_json=payload,
                        schema_version=profile.schema_version,
                        verification_status=profile.verification_status.value,
                        created_at=profile.created_at,
                        updated_at=profile.updated_at,
                    )
                )
            else:
                record.name = profile.name
                record.architecture_id = profile.architecture_id
                record.parent_family_id = profile.parent_family_id
                record.payload_json = payload
                record.schema_version = profile.schema_version
                record.verification_status = profile.verification_status.value
                record.updated_at = profile.updated_at
        return profile

    def get_family(self, family_id: str) -> FamilyProfile:
        with self._database.session() as session:
            record = session.get(FamilyRecord, family_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Family not found: {family_id}",
                    code="HARDWARE_NOT_FOUND",
                    context={"family_id": family_id},
                )
            return FamilyProfile.from_dict(json.loads(record.payload_json))

    def list_families(self, architecture_id: str | None = None) -> list[FamilyProfile]:
        statement = select(FamilyRecord)
        if architecture_id is not None:
            statement = statement.where(FamilyRecord.architecture_id == architecture_id)
        statement = statement.order_by(FamilyRecord.created_at, FamilyRecord.family_id)
        with self._database.session() as session:
            return [
                FamilyProfile.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    def delete_family(self, family_id: str) -> None:
        with self._database.session() as session:
            record = session.get(FamilyRecord, family_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Family not found: {family_id}",
                    code="HARDWARE_NOT_FOUND",
                )
            session.delete(record)

    # -- chip -------------------------------------------------------------

    def save_chip(self, profile: ChipProfile) -> ChipProfile:
        profile.updated_at = datetime.now(UTC)
        with self._database.session() as session:
            record = session.get(ChipRecord, profile.chip_id)
            payload = json.dumps(profile.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    ChipRecord(
                        chip_id=profile.chip_id,
                        manufacturer=profile.manufacturer,
                        family_id=profile.family_id,
                        architecture_id=profile.architecture_id,
                        part_number=profile.part_number,
                        payload_json=payload,
                        schema_version=profile.schema_version,
                        verification_status=profile.verification_status.value,
                        created_at=profile.created_at,
                        updated_at=profile.updated_at,
                    )
                )
            else:
                record.manufacturer = profile.manufacturer
                record.family_id = profile.family_id
                record.architecture_id = profile.architecture_id
                record.part_number = profile.part_number
                record.payload_json = payload
                record.schema_version = profile.schema_version
                record.verification_status = profile.verification_status.value
                record.updated_at = profile.updated_at
        return profile

    def get_chip(self, chip_id: str) -> ChipProfile:
        with self._database.session() as session:
            record = session.get(ChipRecord, chip_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Chip not found: {chip_id}",
                    code="HARDWARE_NOT_FOUND",
                    context={"chip_id": chip_id},
                )
            return ChipProfile.from_dict(json.loads(record.payload_json))

    def list_chips(self, family_id: str | None = None) -> list[ChipProfile]:
        statement = select(ChipRecord)
        if family_id is not None:
            statement = statement.where(ChipRecord.family_id == family_id)
        statement = statement.order_by(ChipRecord.created_at, ChipRecord.chip_id)
        with self._database.session() as session:
            return [
                ChipProfile.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    def delete_chip(self, chip_id: str) -> None:
        with self._database.session() as session:
            record = session.get(ChipRecord, chip_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Chip not found: {chip_id}",
                    code="HARDWARE_NOT_FOUND",
                )
            session.delete(record)

    # -- board ------------------------------------------------------------

    def save_board(self, profile: BoardProfile) -> BoardProfile:
        profile.updated_at = datetime.now(UTC)
        with self._database.session() as session:
            record = session.get(BoardRecord, profile.board_id)
            payload = json.dumps(profile.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    BoardRecord(
                        board_id=profile.board_id,
                        manufacturer=profile.manufacturer,
                        name=profile.name,
                        chip_id=profile.chip_id,
                        payload_json=payload,
                        schema_version=profile.schema_version,
                        verification_status=profile.verification_status.value,
                        created_at=profile.created_at,
                        updated_at=profile.updated_at,
                    )
                )
            else:
                record.manufacturer = profile.manufacturer
                record.name = profile.name
                record.chip_id = profile.chip_id
                record.payload_json = payload
                record.schema_version = profile.schema_version
                record.verification_status = profile.verification_status.value
                record.updated_at = profile.updated_at
        return profile

    def get_board(self, board_id: str) -> BoardProfile:
        with self._database.session() as session:
            record = session.get(BoardRecord, board_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Board not found: {board_id}",
                    code="HARDWARE_NOT_FOUND",
                    context={"board_id": board_id},
                )
            return BoardProfile.from_dict(json.loads(record.payload_json))

    def list_boards(self, chip_id: str | None = None) -> list[BoardProfile]:
        statement = select(BoardRecord)
        if chip_id is not None:
            statement = statement.where(BoardRecord.chip_id == chip_id)
        statement = statement.order_by(BoardRecord.created_at, BoardRecord.board_id)
        with self._database.session() as session:
            return [
                BoardProfile.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    def delete_board(self, board_id: str) -> None:
        with self._database.session() as session:
            record = session.get(BoardRecord, board_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Board not found: {board_id}",
                    code="HARDWARE_NOT_FOUND",
                )
            session.delete(record)

    # -- target -----------------------------------------------------------

    def save_target(self, profile: TargetProfile) -> TargetProfile:
        profile.updated_at = datetime.now(UTC)
        with self._database.session() as session:
            record = session.get(TargetRecord, profile.target_id)
            payload = json.dumps(profile.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    TargetRecord(
                        target_id=profile.target_id,
                        name=profile.name,
                        target_type=profile.target_type.value,
                        architecture_id=profile.architecture_id,
                        family_id=profile.family_id,
                        chip_id=profile.chip_id,
                        board_id=profile.board_id,
                        payload_json=payload,
                        schema_version=profile.schema_version,
                        profile_version=profile.profile_version,
                        verification_status=profile.verification_status.value,
                        created_at=profile.created_at,
                        updated_at=profile.updated_at,
                    )
                )
            else:
                record.name = profile.name
                record.target_type = profile.target_type.value
                record.architecture_id = profile.architecture_id
                record.family_id = profile.family_id
                record.chip_id = profile.chip_id
                record.board_id = profile.board_id
                record.payload_json = payload
                record.schema_version = profile.schema_version
                record.profile_version = profile.profile_version
                record.verification_status = profile.verification_status.value
                record.updated_at = profile.updated_at
        return profile

    def get_target(self, target_id: str) -> TargetProfile:
        with self._database.session() as session:
            record = session.get(TargetRecord, target_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Target not found: {target_id}",
                    code="HARDWARE_NOT_FOUND",
                    context={"target_id": target_id},
                )
            return TargetProfile.from_dict(json.loads(record.payload_json))

    def list_targets(self, chip_id: str | None = None) -> list[TargetProfile]:
        statement = select(TargetRecord)
        if chip_id is not None:
            statement = statement.where(TargetRecord.chip_id == chip_id)
        statement = statement.order_by(TargetRecord.created_at, TargetRecord.target_id)
        with self._database.session() as session:
            return [
                TargetProfile.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    def delete_target(self, target_id: str) -> None:
        with self._database.session() as session:
            record = session.get(TargetRecord, target_id)
            if record is None:
                raise HardwareHierarchyError(
                    f"Target not found: {target_id}",
                    code="HARDWARE_NOT_FOUND",
                )
            session.delete(record)
