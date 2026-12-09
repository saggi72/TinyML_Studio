"""Import service: public application API for dataset imports.

Coordinates request validation, inspection, detection, adapter resolution, job creation,
task execution, staging, persistence and event emission. Contains no parser logic and no
GUI behavior.
"""

from __future__ import annotations

import logging
from pathlib import Path

from tinyml.application.importing.pipeline import ImportPipeline
from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import (
    ImportCancelledError,
    ImportRequestError,
    ImportStorageError,
    TinyMLException,
)
from tinyml.core.tasks.task import TaskCancelledError, TaskContext
from tinyml.core.tasks.task_manager import TaskManager
from tinyml.domain.dataset.repository import DatasetRepository
from tinyml.domain.importing.detection import FormatDetectorPort
from tinyml.domain.importing.job import ImportJob
from tinyml.domain.importing.reader import PreviewRequest, PreviewResult
from tinyml.domain.importing.registry import ReaderAdapterRegistry
from tinyml.domain.importing.request import ImportRequest
from tinyml.domain.importing.result import ImportResult, RecoveryRecord
from tinyml.domain.importing.status import ImportStatus
from tinyml.infrastructure.importing.staging import StagingManager

logger = logging.getLogger("tinyml.importing.service")


class ImportService:
    """Application-facing import API."""

    def __init__(
        self,
        repository: DatasetRepository,
        detector: FormatDetectorPort,
        registry: ReaderAdapterRegistry,
        task_manager: TaskManager,
        event_bus: EventBus,
    ) -> None:
        self._repository = repository
        self._detector = detector
        self._registry = registry
        self._task_manager = task_manager
        self._event_bus = event_bus
        self._pipeline = ImportPipeline(repository, detector, registry, event_bus)
        self._jobs: dict[str, ImportJob] = {}
        self._results: dict[str, ImportResult] = {}

    # -- inspection -------------------------------------------------------

    def inspect_import(self, request: ImportRequest) -> list:
        """Detect formats for all source files without importing."""
        return [self._detector.detect(path) for path in request.source_files]

    def preview_import(self, request: ImportRequest, *, max_rows: int = 10) -> list[PreviewResult]:
        """Preview each source file through its resolved reader."""
        previews: list[PreviewResult] = []
        for path in request.source_files:
            detection = self._detector.detect(path)
            if not detection.is_detected:
                raise ImportRequestError(
                    f"Cannot preview {path.name}: format not detected",
                    code="IMPORT_PREVIEW_UNSUPPORTED",
                    context={"path": str(path)},
                )
            reader = self._registry.resolve(detection.format_id)
            previews.append(reader.preview(PreviewRequest(path=path, max_rows=max_rows)))
        return previews

    # -- execution --------------------------------------------------------

    def submit_import(self, request: ImportRequest, project_path: Path) -> ImportJob:
        """Create a job and execute it on the existing task manager."""
        job = ImportJob(import_id=request.import_id)
        self._jobs[request.import_id] = job
        self._event_bus.emit(
            EventType.DATASET_IMPORT_REQUESTED,
            {
                "import_id": request.import_id,
                "job_id": job.job_id,
                "project_id": request.project_id,
                "dataset_name": request.dataset_name,
                "source_count": len(request.source_files),
            },
            correlation_id=request.import_id,
            source="import_service",
        )

        def body(context: TaskContext) -> ImportResult:
            return self._execute(request, job, project_path, context)

        task = self._task_manager.submit("dataset_import", f"Import {request.dataset_name}", body)
        job.task_id = task.task_id
        return job

    def _execute(
        self,
        request: ImportRequest,
        job: ImportJob,
        project_path: Path,
        context: TaskContext,
    ) -> ImportResult:
        job.transition(ImportStatus.INSPECTING)
        self._event_bus.emit(
            EventType.DATASET_IMPORT_STARTED,
            {
                "import_id": request.import_id,
                "job_id": job.job_id,
                "project_id": request.project_id,
            },
            correlation_id=request.import_id,
            source="import_service",
        )
        try:
            result = self._pipeline.run(
                request,
                job,
                project_path,
                check_cancelled=context.check_cancelled,
            )
        except ImportCancelledError:
            # Pipeline already finalized the job as CANCELLED.
            self._results[request.import_id] = ImportResult(
                import_id=request.import_id,
                status=ImportStatus.CANCELLED,
                errors=("cancelled",),
            )
            raise TaskCancelledError(f"Import {request.import_id} cancelled") from None
        except TinyMLException as exc:
            self._results[request.import_id] = ImportResult(
                import_id=request.import_id,
                status=ImportStatus.FAILED,
                errors=(str(exc),),
            )
            raise
        self._results[request.import_id] = result
        self._event_bus.emit(
            EventType.DATASET_IMPORT_COMPLETED,
            {
                "import_id": request.import_id,
                "job_id": job.job_id,
                "project_id": request.project_id,
                "dataset_id": result.dataset_id,
                "version_id": result.version_id,
            },
            correlation_id=request.import_id,
            source="import_service",
        )
        return result

    # -- status -----------------------------------------------------------

    def get_import_status(self, import_id: str) -> ImportJob:
        try:
            return self._jobs[import_id]
        except KeyError as exc:
            raise ImportRequestError(
                f"Unknown import: {import_id}",
                code="IMPORT_NOT_FOUND",
                context={"import_id": import_id},
            ) from exc

    def get_import_result(self, import_id: str) -> ImportResult | None:
        return self._results.get(import_id)

    def cancel_import(self, import_id: str) -> bool:
        """Request cooperative cancellation of a running import."""
        job = self.get_import_status(import_id)
        accepted = job.request_cancellation()
        if accepted:
            self._event_bus.emit(
                EventType.DATASET_IMPORT_CANCEL_REQUESTED,
                {"import_id": import_id, "job_id": job.job_id},
                correlation_id=import_id,
                source="import_service",
            )
            if job.task_id is not None:
                self._task_manager.cancel(job.task_id)
        return accepted

    # -- recovery ---------------------------------------------------------

    def inspect_recovery(self, project_path: Path) -> list[RecoveryRecord]:
        """Return recovery records and leftover staging workspaces for a project."""
        records: list[RecoveryRecord] = []
        recovery_dir = project_path / "datasets" / ".recovery"
        if recovery_dir.is_dir():
            import json

            for path in sorted(recovery_dir.glob("*.json")):
                try:
                    records.append(RecoveryRecord.from_dict(json.loads(path.read_text("utf-8"))))
                except (OSError, ValueError, KeyError):
                    logger.warning("Unreadable recovery record: %s", path)
        staging = StagingManager(project_path)
        for import_id in staging.list_workspaces():
            if not any(r.import_id == import_id for r in records):
                records.append(
                    RecoveryRecord(
                        import_id=import_id,
                        project_id="",
                        dataset_id=None,
                        version_id=None,
                        version_number=None,
                        staging_path=str(staging.workspace(import_id)),
                        stage="UNKNOWN",
                        recoverable=True,
                        reason="leftover staging workspace",
                    )
                )
        return records

    def discard_recovery(self, project_path: Path, import_id: str) -> None:
        """Remove a recovery record and its staging workspace."""
        record_path = project_path / "datasets" / ".recovery" / f"{import_id}.json"
        if record_path.is_file():
            record_path.unlink()
        try:
            StagingManager(project_path).cleanup(import_id)
        except ImportStorageError:
            logger.warning("Failed to clean staging for %s", import_id, exc_info=True)
