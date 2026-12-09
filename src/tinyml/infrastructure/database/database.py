"""Database foundation: engine, session factory and schema initialization.

Sessions are short-lived and created per unit of work via :meth:`Database.session`;
no global session object is shared between components.

Schema creation goes through the migration runner (``migrations.py``) so that Phase 01
databases upgrade in place and fresh databases are created consistently.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from tinyml.core.exceptions import DatabaseError
from tinyml.infrastructure.database.migrations import LATEST_SCHEMA_VERSION, run_migrations
from tinyml.infrastructure.database.models import AppMetadataRecord

#: Latest schema version supported by this build (kept for compatibility).
DATABASE_SCHEMA_VERSION = str(LATEST_SCHEMA_VERSION)


class Database:
    """Owns the SQLAlchemy engine and session factory."""

    def __init__(self, database_path: Path | str) -> None:
        if database_path != ":memory:":
            Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        try:
            self._engine: Engine = create_engine(
                f"sqlite:///{database_path}" if database_path != ":memory:" else "sqlite://",
                future=True,
            )
        except Exception as exc:  # noqa: BLE001 - wrap as domain error
            raise DatabaseError(
                "Failed to create database engine",
                code="DATABASE_ENGINE_ERROR",
                context={"error": str(exc)},
            ) from exc

        # Enforce foreign keys on every connection (SQLite default is OFF).
        @event.listens_for(self._engine, "connect")
        def _enable_foreign_keys(dbapi_connection, _record) -> None:  # noqa: ANN001
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()

        self._session_factory = sessionmaker(bind=self._engine, expire_on_commit=False)

    @property
    def engine(self) -> Engine:
        return self._engine

    def initialize(self) -> None:
        """Run pending migrations and record the schema version."""
        try:
            run_migrations(self._engine)
        except DatabaseError:
            raise
        except Exception as exc:  # noqa: BLE001 - wrap as domain error
            raise DatabaseError(
                "Failed to initialize database schema",
                code="DATABASE_INIT_ERROR",
                context={"error": str(exc)},
            ) from exc

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Provide a transactional session scope."""
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_metadata(self, key: str) -> str | None:
        with self.session() as session:
            record = session.get(AppMetadataRecord, key)
            return record.value if record is not None else None

    def set_metadata(self, key: str, value: str) -> None:
        with self.session() as session:
            record = session.get(AppMetadataRecord, key)
            if record is None:
                session.add(AppMetadataRecord(key=key, value=value))
            else:
                record.value = value

    def all_metadata(self) -> dict[str, str]:
        with self.session() as session:
            records = session.scalars(select(AppMetadataRecord)).all()
            return {r.key: r.value for r in records}

    def dispose(self) -> None:
        self._engine.dispose()
