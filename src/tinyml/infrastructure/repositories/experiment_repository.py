"""Experiment tracking repository (VS1-A, Phase 08 subset)."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from tinyml.core.exceptions import TinyMLException
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.database.models import (
    RunArtifactRecord,
    RunMetricRecord,
    RunParamRecord,
    TrainingRunRecord,
)


class ExperimentError(TinyMLException):
    """Experiment tracking failure."""

    default_code = "EXPERIMENT_ERROR"


@dataclass
class TrainingRun:
    """One training run record."""

    run_id: str
    spec_hash: str
    dataset_version_id: str
    seed: int
    status: str = "PENDING"
    worker_exit_code: int | None = None
    params: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def is_terminal(self) -> bool:
        return self.status in ("COMPLETED", "FAILED", "CANCELLED")


class ExperimentRepository:
    """Persists training runs, params, metrics and artifact links."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def create_run(
        self,
        spec_hash: str,
        dataset_version_id: str,
        seed: int,
        params: dict[str, Any] | None = None,
    ) -> TrainingRun:
        run = TrainingRun(
            run_id=uuid.uuid4().hex,
            spec_hash=spec_hash,
            dataset_version_id=dataset_version_id,
            seed=seed,
            params=params or {},
        )
        with self._database.session() as session:
            session.add(
                TrainingRunRecord(
                    run_id=run.run_id,
                    spec_hash=run.spec_hash,
                    dataset_version_id=run.dataset_version_id,
                    seed=run.seed,
                    status=run.status,
                    payload_json=json.dumps({}, ensure_ascii=False),
                    created_at=run.created_at,
                )
            )
            for name, value in run.params.items():
                session.add(
                    RunParamRecord(
                        param_id=uuid.uuid4().hex,
                        run_id=run.run_id,
                        name=name,
                        value_json=json.dumps(value, ensure_ascii=False),
                    )
                )
        return run

    def mark_running(self, run_id: str) -> None:
        self._update_status(run_id, "RUNNING", started_at=datetime.now(UTC))

    def mark_completed(
        self,
        run_id: str,
        metrics: dict[str, float],
        artifacts: list[dict[str, Any]],
        *,
        worker_exit_code: int = 0,
    ) -> None:
        with self._database.session() as session:
            record = session.get(TrainingRunRecord, run_id)
            if record is None:
                raise ExperimentError(
                    f"Training run not found: {run_id}",
                    code="EXPERIMENT_RUN_NOT_FOUND",
                )
            if record.status in ("COMPLETED", "FAILED", "CANCELLED"):
                raise ExperimentError(
                    f"Training run is immutable: {run_id}",
                    code="EXPERIMENT_RUN_IMMUTABLE",
                    context={"status": record.status},
                )
            record.status = "COMPLETED"
            record.worker_exit_code = worker_exit_code
            record.completed_at = datetime.now(UTC)
            for name, value in metrics.items():
                session.add(
                    RunMetricRecord(
                        metric_id=uuid.uuid4().hex,
                        run_id=run_id,
                        name=name,
                        value=float(value),
                    )
                )
            for artifact in artifacts:
                session.add(
                    RunArtifactRecord(
                        link_id=uuid.uuid4().hex,
                        run_id=run_id,
                        model_id=artifact["model_id"],
                        model_version=int(artifact["model_version"]),
                        artifact_sha256=artifact["artifact_sha256"],
                    )
                )

    def mark_failed(self, run_id: str, *, worker_exit_code: int = 1) -> None:
        self._update_status(
            run_id, "FAILED", completed_at=datetime.now(UTC), worker_exit_code=worker_exit_code
        )

    def mark_cancelled(self, run_id: str) -> None:
        self._update_status(run_id, "CANCELLED", completed_at=datetime.now(UTC))

    def get_run(self, run_id: str) -> TrainingRun:
        with self._database.session() as session:
            record = session.get(TrainingRunRecord, run_id)
            if record is None:
                raise ExperimentError(
                    f"Training run not found: {run_id}",
                    code="EXPERIMENT_RUN_NOT_FOUND",
                )
            params = {
                p.name: json.loads(p.value_json)
                for p in session.scalars(
                    select(RunParamRecord).where(RunParamRecord.run_id == run_id)
                ).all()
            }
            metrics = {
                m.name: m.value
                for m in session.scalars(
                    select(RunMetricRecord).where(RunMetricRecord.run_id == run_id)
                ).all()
            }
            artifacts = [
                {
                    "model_id": a.model_id,
                    "model_version": a.model_version,
                    "artifact_sha256": a.artifact_sha256,
                }
                for a in session.scalars(
                    select(RunArtifactRecord).where(RunArtifactRecord.run_id == run_id)
                ).all()
            ]
            return TrainingRun(
                run_id=record.run_id,
                spec_hash=record.spec_hash,
                dataset_version_id=record.dataset_version_id,
                seed=record.seed,
                status=record.status,
                worker_exit_code=record.worker_exit_code,
                params=params,
                metrics=metrics,
                artifacts=artifacts,
                started_at=record.started_at,
                completed_at=record.completed_at,
                created_at=record.created_at,
            )

    def list_runs(self, spec_hash: str | None = None) -> list[TrainingRun]:
        statement = select(TrainingRunRecord).order_by(TrainingRunRecord.created_at)
        if spec_hash is not None:
            statement = statement.where(TrainingRunRecord.spec_hash == spec_hash)
        with self._database.session() as session:
            run_ids = [r.run_id for r in session.scalars(statement).all()]
        return [self.get_run(run_id) for run_id in run_ids]

    def _update_status(self, run_id: str, status: str, **fields: Any) -> None:
        with self._database.session() as session:
            record = session.get(TrainingRunRecord, run_id)
            if record is None:
                raise ExperimentError(
                    f"Training run not found: {run_id}",
                    code="EXPERIMENT_RUN_NOT_FOUND",
                )
            if record.status in ("COMPLETED", "FAILED", "CANCELLED"):
                raise ExperimentError(
                    f"Training run is immutable: {run_id}",
                    code="EXPERIMENT_RUN_IMMUTABLE",
                )
            record.status = status
            for name, value in fields.items():
                setattr(record, name, value)
