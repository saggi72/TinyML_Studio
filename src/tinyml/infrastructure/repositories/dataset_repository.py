"""SQLite dataset repository implementation."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from tinyml.core.exceptions import DatasetError
from tinyml.domain.dataset.dataset import Dataset, DatasetLifecycle, DatasetMetadata, DatasetType
from tinyml.domain.dataset.repository import DatasetRepository
from tinyml.domain.dataset.version import DatasetVersion
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.models import DatasetRecord, DatasetVersionRecord


def _as_utc(value: datetime) -> datetime:
    """SQLite drops timezone info; restore UTC awareness on read."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def _dataset_to_record(dataset: Dataset) -> DatasetRecord:
    return DatasetRecord(
        dataset_id=dataset.dataset_id,
        project_id=dataset.project_id,
        name=dataset.name,
        dataset_type=dataset.dataset_type.value,
        lifecycle=dataset.lifecycle.value,
        description=dataset.description,
        metadata_json=json.dumps(dataset.metadata.to_dict(), ensure_ascii=False),
        current_version=dataset.current_version,
        created_at=dataset.created_at,
        updated_at=dataset.updated_at,
    )


def _record_to_dataset(record: DatasetRecord) -> Dataset:
    return Dataset(
        dataset_id=record.dataset_id,
        project_id=record.project_id,
        name=record.name,
        dataset_type=DatasetType(record.dataset_type),
        lifecycle=DatasetLifecycle(record.lifecycle),
        description=record.description,
        metadata=DatasetMetadata.from_dict(json.loads(record.metadata_json or "{}")),
        current_version=record.current_version,
        created_at=_as_utc(record.created_at),
        updated_at=_as_utc(record.updated_at),
    )


class SqliteDatasetRepository(DatasetRepository):
    """Dataset repository backed by the application SQLite database."""

    def __init__(self, database: Database) -> None:
        self._database = database

    # -- datasets ---------------------------------------------------------

    def create_dataset(self, dataset: Dataset) -> Dataset:
        try:
            with self._database.session() as session:
                session.add(_dataset_to_record(dataset))
        except IntegrityError as exc:
            raise DatasetError(
                f"Dataset already exists: {dataset.dataset_id}",
                code="DATASET_DUPLICATE",
                context={"dataset_id": dataset.dataset_id},
            ) from exc
        return dataset

    def get_dataset(self, dataset_id: str) -> Dataset:
        with self._database.session() as session:
            record = session.get(DatasetRecord, dataset_id)
            if record is None:
                raise DatasetError(
                    f"Dataset not found: {dataset_id}",
                    code="DATASET_NOT_FOUND",
                    context={"dataset_id": dataset_id},
                )
            return _record_to_dataset(record)

    def list_datasets(
        self,
        project_id: str,
        *,
        lifecycle: DatasetLifecycle | None = None,
    ) -> list[Dataset]:
        statement = select(DatasetRecord).where(DatasetRecord.project_id == project_id)
        if lifecycle is not None:
            statement = statement.where(DatasetRecord.lifecycle == lifecycle.value)
        statement = statement.order_by(DatasetRecord.created_at, DatasetRecord.dataset_id)
        with self._database.session() as session:
            return [_record_to_dataset(r) for r in session.scalars(statement).all()]

    def update_dataset(self, dataset: Dataset) -> Dataset:
        dataset.updated_at = datetime.now(UTC)
        with self._database.session() as session:
            record = session.get(DatasetRecord, dataset.dataset_id)
            if record is None:
                raise DatasetError(
                    f"Dataset not found: {dataset.dataset_id}",
                    code="DATASET_NOT_FOUND",
                    context={"dataset_id": dataset.dataset_id},
                )
            record.name = dataset.name
            record.dataset_type = dataset.dataset_type.value
            record.lifecycle = dataset.lifecycle.value
            record.description = dataset.description
            record.metadata_json = json.dumps(dataset.metadata.to_dict(), ensure_ascii=False)
            record.current_version = dataset.current_version
            record.updated_at = dataset.updated_at
        return dataset

    def archive_dataset(self, dataset_id: str) -> Dataset:
        dataset = self.get_dataset(dataset_id)
        dataset.lifecycle = DatasetLifecycle.ARCHIVED
        return self.update_dataset(dataset)

    def delete_dataset(self, dataset_id: str) -> None:
        with self._database.session() as session:
            record = session.get(DatasetRecord, dataset_id)
            if record is None:
                raise DatasetError(
                    f"Dataset not found: {dataset_id}",
                    code="DATASET_NOT_FOUND",
                    context={"dataset_id": dataset_id},
                )
            # Bulk delete keeps behaviour independent of PRAGMA/cascade settings.
            session.execute(
                delete(DatasetVersionRecord).where(DatasetVersionRecord.dataset_id == dataset_id)
            )
            session.delete(record)

    # -- versions ---------------------------------------------------------

    def create_version(self, version: DatasetVersion) -> DatasetVersion:
        with self._database.session() as session:
            dataset = session.get(DatasetRecord, version.dataset_id)
            if dataset is None:
                raise DatasetError(
                    f"Dataset not found: {version.dataset_id}",
                    code="DATASET_NOT_FOUND",
                    context={"dataset_id": version.dataset_id},
                )
            session.add(
                DatasetVersionRecord(
                    version_id=version.version_id,
                    dataset_id=version.dataset_id,
                    version_number=version.version_number,
                    content_checksum=version.content_checksum,
                    payload_json=json.dumps(version.to_dict(), ensure_ascii=False),
                    created_at=version.created_at,
                )
            )
            try:
                session.flush()
            except IntegrityError as exc:
                raise DatasetError(
                    f"Version {version.version_number} already exists for dataset "
                    f"{version.dataset_id}",
                    code="DATASET_VERSION_DUPLICATE",
                    context={
                        "dataset_id": version.dataset_id,
                        "version_number": version.version_number,
                    },
                ) from exc
        return version

    def get_version(self, dataset_id: str, version_number: int) -> DatasetVersion:
        with self._database.session() as session:
            record = session.scalars(
                select(DatasetVersionRecord).where(
                    DatasetVersionRecord.dataset_id == dataset_id,
                    DatasetVersionRecord.version_number == version_number,
                )
            ).first()
            if record is None:
                raise DatasetError(
                    f"Version {version_number} not found for dataset {dataset_id}",
                    code="DATASET_VERSION_NOT_FOUND",
                    context={"dataset_id": dataset_id, "version_number": version_number},
                )
            return DatasetVersion.from_dict(json.loads(record.payload_json))

    def list_versions(self, dataset_id: str) -> list[DatasetVersion]:
        statement = (
            select(DatasetVersionRecord)
            .where(DatasetVersionRecord.dataset_id == dataset_id)
            .order_by(DatasetVersionRecord.version_number)
        )
        with self._database.session() as session:
            return [
                DatasetVersion.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    def set_current_version(self, dataset_id: str, version_number: int) -> Dataset:
        # Validates that the version exists before updating the dataset row.
        self.get_version(dataset_id, version_number)
        dataset = self.get_dataset(dataset_id)
        dataset.current_version = version_number
        return self.update_dataset(dataset)
