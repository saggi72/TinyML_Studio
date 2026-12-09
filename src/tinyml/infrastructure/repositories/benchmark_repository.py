"""Benchmark repository with evidence-kind enforcement (VS1-B 5.13).

A ``MEASURED`` row is rejected unless it references a device session whose identity
check passed. Records are immutable once stored.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import select

from tinyml.core.exceptions import TinyMLException
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.models import (
    BenchmarkMeasurementRow,
    BenchmarkRunRow,
    BuildRecordRow,
    DeviceSessionRow,
    HardwareObservationRow,
)


class BenchmarkError(TinyMLException):
    """Benchmark persistence failure."""

    default_code = "BENCHMARK_ERROR"


class EvidenceKind(StrEnum):
    """Evidence label. Never promoted from one kind to another."""

    ESTIMATED = "ESTIMATED"
    STATIC_ANALYSIS = "STATIC_ANALYSIS"
    MEASURED = "MEASURED"
    SIMULATED = "SIMULATED"


@dataclass
class DeviceSession:
    """One device session with its identity check result."""

    session_id: str
    board_id: str
    idcode: str | None = None
    identity_verified: bool = False
    probe_info: dict[str, Any] = field(default_factory=dict)
    channel: str = "uart"
    firmware_build_hash: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class BenchmarkMeasurement:
    """One measurement row."""

    metric: str
    stage: str
    value: float
    unit: str
    evidence_kind: EvidenceKind


class BenchmarkRepository:
    """Persists build records, device sessions, observations and measurements."""

    def __init__(self, database: Database) -> None:
        self._database = database

    # -- build records ----------------------------------------------------

    def save_build_record(self, record: dict[str, Any]) -> str:
        build_id = uuid.uuid4().hex
        with self._database.session() as session:
            session.add(
                BuildRecordRow(
                    build_id=build_id,
                    variant=record.get("variant", "unknown"),
                    elf_sha256=record.get("elf_sha256"),
                    payload_json=json.dumps(record, ensure_ascii=False),
                )
            )
        return build_id

    def get_build_record(self, build_id: str) -> dict[str, Any]:
        with self._database.session() as session:
            row = session.get(BuildRecordRow, build_id)
            if row is None:
                raise BenchmarkError(
                    f"Build record not found: {build_id}",
                    code="BENCHMARK_BUILD_NOT_FOUND",
                )
            return json.loads(row.payload_json)

    # -- device sessions --------------------------------------------------

    def create_device_session(
        self,
        board_id: str,
        *,
        idcode: str | None = None,
        identity_verified: bool = False,
        probe_info: dict[str, Any] | None = None,
        channel: str = "uart",
        firmware_build_hash: str | None = None,
    ) -> DeviceSession:
        session_record = DeviceSession(
            session_id=uuid.uuid4().hex,
            board_id=board_id,
            idcode=idcode,
            identity_verified=identity_verified,
            probe_info=probe_info or {},
            channel=channel,
            firmware_build_hash=firmware_build_hash,
        )
        with self._database.session() as session:
            session.add(
                DeviceSessionRow(
                    session_id=session_record.session_id,
                    board_id=board_id,
                    idcode=idcode,
                    identity_verified=identity_verified,
                    payload_json=json.dumps(
                        {
                            "probe_info": session_record.probe_info,
                            "channel": channel,
                            "firmware_build_hash": firmware_build_hash,
                        },
                        ensure_ascii=False,
                    ),
                    created_at=session_record.created_at,
                )
            )
        return session_record

    def get_device_session(self, session_id: str) -> DeviceSession:
        with self._database.session() as session:
            row = session.get(DeviceSessionRow, session_id)
            if row is None:
                raise BenchmarkError(
                    f"Device session not found: {session_id}",
                    code="BENCHMARK_SESSION_NOT_FOUND",
                )
            payload = json.loads(row.payload_json)
            return DeviceSession(
                session_id=row.session_id,
                board_id=row.board_id,
                idcode=row.idcode,
                identity_verified=row.identity_verified,
                probe_info=payload.get("probe_info", {}),
                channel=payload.get("channel", "uart"),
                firmware_build_hash=payload.get("firmware_build_hash"),
                created_at=row.created_at,
            )

    # -- observations -----------------------------------------------------

    def save_observation(self, session_id: str, register_name: str, value: str) -> None:
        with self._database.session() as session:
            session.add(
                HardwareObservationRow(
                    observation_id=uuid.uuid4().hex,
                    session_id=session_id,
                    register_name=register_name,
                    value=value,
                )
            )

    def list_observations(self, session_id: str) -> list[dict[str, str]]:
        statement = select(HardwareObservationRow).where(
            HardwareObservationRow.session_id == session_id
        )
        with self._database.session() as session:
            return [
                {"register": row.register_name, "value": row.value}
                for row in session.scalars(statement).all()
            ]

    # -- benchmark runs ---------------------------------------------------

    def create_run(
        self,
        variant: str,
        condition: dict[str, Any],
        *,
        session_id: str | None = None,
    ) -> str:
        import hashlib

        condition_hash = hashlib.sha256(
            json.dumps(condition, sort_keys=True).encode("utf-8")
        ).hexdigest()
        run_id = uuid.uuid4().hex
        with self._database.session() as session:
            session.add(
                BenchmarkRunRow(
                    run_id=run_id,
                    variant=variant,
                    condition_hash=condition_hash,
                    session_id=session_id,
                    payload_json=json.dumps(condition, ensure_ascii=False),
                )
            )
        return run_id

    def add_measurement(
        self,
        run_id: str,
        measurement: BenchmarkMeasurement,
    ) -> None:
        """Store one measurement, enforcing the evidence-kind rule."""
        if measurement.evidence_kind == EvidenceKind.MEASURED:
            with self._database.session() as session:
                run = session.get(BenchmarkRunRow, run_id)
                if run is None:
                    raise BenchmarkError(
                        f"Benchmark run not found: {run_id}",
                        code="BENCHMARK_RUN_NOT_FOUND",
                    )
                if run.session_id is None:
                    raise BenchmarkError(
                        "MEASURED requires a device session",
                        code="BENCHMARK_MEASURED_WITHOUT_SESSION",
                    )
                device_session = session.get(DeviceSessionRow, run.session_id)
                if device_session is None or not device_session.identity_verified:
                    raise BenchmarkError(
                        "MEASURED requires a device session whose identity check passed",
                        code="BENCHMARK_MEASURED_UNVERIFIED_SESSION",
                    )
        with self._database.session() as session:
            session.add(
                BenchmarkMeasurementRow(
                    measurement_id=uuid.uuid4().hex,
                    run_id=run_id,
                    metric=measurement.metric,
                    stage=measurement.stage,
                    value=measurement.value,
                    unit=measurement.unit,
                    evidence_kind=measurement.evidence_kind.value,
                )
            )

    def list_measurements(self, run_id: str) -> list[dict[str, Any]]:
        statement = select(BenchmarkMeasurementRow).where(
            BenchmarkMeasurementRow.run_id == run_id
        )
        with self._database.session() as session:
            return [
                {
                    "metric": row.metric,
                    "stage": row.stage,
                    "value": row.value,
                    "unit": row.unit,
                    "evidence_kind": row.evidence_kind,
                }
                for row in session.scalars(statement).all()
            ]
