"""SQLite/SQLAlchemy database foundation."""

from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.migrations import (
    LATEST_SCHEMA_VERSION,
    MIGRATIONS,
    Migration,
    get_current_version,
    run_migrations,
)
from tinyml.infrastructure.database.models import (
    AppMetadataRecord,
    Base,
    DatasetRecord,
    DatasetVersionRecord,
    TaskRecord,
)

__all__ = [
    "AppMetadataRecord",
    "Base",
    "Database",
    "DatasetRecord",
    "DatasetVersionRecord",
    "LATEST_SCHEMA_VERSION",
    "MIGRATIONS",
    "Migration",
    "TaskRecord",
    "get_current_version",
    "run_migrations",
]
