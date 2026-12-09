"""SQLite runtime repository (ADP-M03)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from tinyml.core.exceptions import RuntimeErrorBase
from tinyml.domain.runtime.adapter import RuntimeInstallationRecord
from tinyml.domain.runtime.compatibility import CompatibilityReport
from tinyml.domain.runtime.descriptor import RuntimeDescriptor
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.models import (
    CompatibilityCheckResultRecord,
    CompatibilityReportRecord,
    RuntimeDescriptorRecord,
    RuntimeInstallationRecordRow,
)


class SqliteRuntimeRepository:
    """Persistence for runtime descriptors, installations and compatibility reports."""

    def __init__(self, database: Database) -> None:
        self._database = database

    # -- descriptors ------------------------------------------------------

    def save_descriptor(self, descriptor: RuntimeDescriptor) -> RuntimeDescriptor:
        with self._database.session() as session:
            record = session.get(RuntimeDescriptorRecord, descriptor.runtime_id)
            payload = json.dumps(descriptor.to_dict(), ensure_ascii=False)
            if record is None:
                session.add(
                    RuntimeDescriptorRecord(
                        runtime_id=descriptor.runtime_id,
                        display_name=descriptor.display_name,
                        descriptor_schema_version=descriptor.descriptor_schema_version,
                        verification_state=descriptor.verification_state.value,
                        payload_json=payload,
                    )
                )
            else:
                record.display_name = descriptor.display_name
                record.descriptor_schema_version = descriptor.descriptor_schema_version
                record.verification_state = descriptor.verification_state.value
                record.payload_json = payload
        return descriptor

    def get_descriptor(self, runtime_id: str) -> RuntimeDescriptor:
        with self._database.session() as session:
            record = session.get(RuntimeDescriptorRecord, runtime_id)
            if record is None:
                raise RuntimeErrorBase(
                    f"Runtime descriptor not found: {runtime_id}",
                    code="RUNTIME_DESCRIPTOR_NOT_FOUND",
                )
            return RuntimeDescriptor.from_dict(json.loads(record.payload_json))

    def list_descriptors(self) -> list[RuntimeDescriptor]:
        statement = select(RuntimeDescriptorRecord).order_by(RuntimeDescriptorRecord.runtime_id)
        with self._database.session() as session:
            return [
                RuntimeDescriptor.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    # -- installations ----------------------------------------------------

    def save_installation(self, record: RuntimeInstallationRecord) -> RuntimeInstallationRecord:
        with self._database.session() as session:
            session.add(
                RuntimeInstallationRecordRow(
                    installation_id=uuid.uuid4().hex,
                    runtime_id=record.runtime_id,
                    status=record.status.value,
                    detected_version=record.detected_version,
                    payload_json=json.dumps(record.to_dict(), ensure_ascii=False),
                    created_at=record.timestamp,
                )
            )
        return record

    def list_installations(self, runtime_id: str | None = None) -> list[RuntimeInstallationRecord]:
        statement = select(RuntimeInstallationRecordRow)
        if runtime_id is not None:
            statement = statement.where(RuntimeInstallationRecordRow.runtime_id == runtime_id)
        statement = statement.order_by(RuntimeInstallationRecordRow.created_at)
        with self._database.session() as session:
            return [
                RuntimeInstallationRecord.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    # -- compatibility reports --------------------------------------------

    def save_report(self, report: CompatibilityReport) -> CompatibilityReport:
        """Store a report immutably. Re-evaluation creates a new report."""
        with self._database.session() as session:
            existing = session.get(CompatibilityReportRecord, report.report_id)
            if existing is not None:
                raise RuntimeErrorBase(
                    f"Compatibility report already stored: {report.report_id}",
                    code="COMPATIBILITY_REPORT_IMMUTABLE",
                )
            session.add(
                CompatibilityReportRecord(
                    report_id=report.report_id,
                    artifact_version_id=getattr(report.request.artifact, "version_id", ""),
                    target_profile_id=report.request.target_profile_id,
                    runtime_id=report.request.runtime_id,
                    overall_status=report.overall_status.value,
                    content_hash=report.content_hash(),
                    payload_json=json.dumps(report.to_dict(), ensure_ascii=False),
                    created_at=report.created_at,
                )
            )
            for check in report.checks:
                session.add(
                    CompatibilityCheckResultRecord(
                        check_result_id=uuid.uuid4().hex,
                        report_id=report.report_id,
                        check_id=check.check_id.value,
                        status=check.status.value,
                        payload_json=json.dumps(check.to_dict(), ensure_ascii=False),
                    )
                )
        return report

    def get_report(self, report_id: str) -> CompatibilityReport:
        with self._database.session() as session:
            record = session.get(CompatibilityReportRecord, report_id)
            if record is None:
                raise RuntimeErrorBase(
                    f"Compatibility report not found: {report_id}",
                    code="COMPATIBILITY_REPORT_NOT_FOUND",
                )
            return CompatibilityReport.from_dict(json.loads(record.payload_json))

    def list_reports(
        self,
        artifact_version_id: str | None = None,
        target_profile_id: str | None = None,
    ) -> list[CompatibilityReport]:
        statement = select(CompatibilityReportRecord)
        if artifact_version_id is not None:
            statement = statement.where(
                CompatibilityReportRecord.artifact_version_id == artifact_version_id
            )
        if target_profile_id is not None:
            statement = statement.where(
                CompatibilityReportRecord.target_profile_id == target_profile_id
            )
        statement = statement.order_by(CompatibilityReportRecord.created_at)
        with self._database.session() as session:
            return [
                CompatibilityReport.from_dict(json.loads(r.payload_json))
                for r in session.scalars(statement).all()
            ]

    def list_check_results(self, report_id: str) -> list[dict]:
        statement = (
            select(CompatibilityCheckResultRecord)
            .where(CompatibilityCheckResultRecord.report_id == report_id)
            .order_by(CompatibilityCheckResultRecord.check_id)
        )
        with self._database.session() as session:
            return [json.loads(r.payload_json) for r in session.scalars(statement).all()]


def _utc_now() -> datetime:
    return datetime.now(UTC)
