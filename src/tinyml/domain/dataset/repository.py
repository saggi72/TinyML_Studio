"""Dataset repository contract (implemented in the infrastructure layer)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from tinyml.domain.dataset.dataset import Dataset, DatasetLifecycle
from tinyml.domain.dataset.version import DatasetVersion


class DatasetRepository(ABC):
    """Persistence contract for datasets and their versions.

    Implementations must:

    - Enforce unique dataset IDs and unique version numbers per dataset.
    - Maintain foreign-key integrity between versions and datasets.
    - Scope every query by ``project_id`` where applicable.
    - Return deterministic ordering (by ``created_at`` then id).
    - Raise :class:`DatasetError` for missing records.
    """

    @abstractmethod
    def create_dataset(self, dataset: Dataset) -> Dataset:
        """Persist a new dataset."""

    @abstractmethod
    def get_dataset(self, dataset_id: str) -> Dataset:
        """Return a dataset by id. Raises when missing."""

    @abstractmethod
    def list_datasets(
        self,
        project_id: str,
        *,
        lifecycle: DatasetLifecycle | None = None,
    ) -> list[Dataset]:
        """List datasets owned by ``project_id`` in deterministic order."""

    @abstractmethod
    def update_dataset(self, dataset: Dataset) -> Dataset:
        """Persist changes to an existing dataset."""

    @abstractmethod
    def archive_dataset(self, dataset_id: str) -> Dataset:
        """Mark a dataset as archived."""

    @abstractmethod
    def delete_dataset(self, dataset_id: str) -> None:
        """Delete a dataset and its versions."""

    @abstractmethod
    def create_version(self, version: DatasetVersion) -> DatasetVersion:
        """Persist a new immutable version. Rejects duplicate version numbers."""

    @abstractmethod
    def get_version(self, dataset_id: str, version_number: int) -> DatasetVersion:
        """Return a version by dataset id and number. Raises when missing."""

    @abstractmethod
    def list_versions(self, dataset_id: str) -> list[DatasetVersion]:
        """List versions of a dataset in ascending version-number order."""

    @abstractmethod
    def set_current_version(self, dataset_id: str, version_number: int) -> Dataset:
        """Point the dataset at an existing version."""
