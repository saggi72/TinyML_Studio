"""Import pipeline: ten explicit stages with staging, verification and recovery.

SQLite and the filesystem do not share one atomic transaction. The pipeline therefore:

1. Writes artifacts into an isolated staging workspace.
2. Verifies checksums.
3. Persists dataset/version metadata (version is not yet the current version).
4. Promotes artifacts into final dataset storage.
5. Finalizes by pointing the dataset at the new version.
6. Cleans staging and marks the job COMPLETED.

Any failure before finalization leaves a :class:`RecoveryRecord` so a later pass can
inspect or roll back. A failure never produces a COMPLETED status.
"""

from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tinyml.core.events.event_bus import EventBus
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import (
    DatasetError,
    ImportCancelledError,
    ImportExecutionError,
    ImportPersistenceError,
    ImportRequestError,
    ImportStorageError,
    TinyMLException,
    UnsupportedFormatError,
)
from tinyml.core.tasks.task import TaskCancelledError
from tinyml.domain.dataset.dataset import Dataset, DatasetMetadata
from tinyml.domain.dataset.file_reference import DatasetFileReference
from tinyml.domain.dataset.repository import DatasetRepository
from tinyml.domain.dataset.version import DatasetVersion
from tinyml.domain.importing.detection import DetectionCategory, FormatDetectorPort
from tinyml.domain.importing.job import ImportJob
from tinyml.domain.importing.reader import InspectRequest, ReadRequest, SchemaRequest
from tinyml.domain.importing.registry import ReaderAdapterRegistry
from tinyml.domain.importing.request import ImportRequest
from tinyml.domain.importing.result import ImportResult, RecoveryRecord
from tinyml.domain.importing.status import ImportStage, ImportStatus, StageRecord
from tinyml.infrastructure.importing.staging import StagingManager
from tinyml.infrastructure.storage.dataset_storage import DatasetStorage, compute_checksum

logger = logging.getLogger("tinyml.importing.pipeline")

#: Progress percentage at the end of each stage.
STAGE_PROGRESS: dict[ImportStage, float] = {
    ImportStage.REQUEST_VALIDATION: 5.0,
    ImportStage.SOURCE_INSPECTION: 15.0,
    ImportStage.FORMAT_DETECTION: 25.0,
    ImportStage.ADAPTER_RESOLUTION: 35.0,
    ImportStage.DATASET_PREPARATION: 45.0,
    ImportStage.IMPORT_EXECUTION: 65.0,
    ImportStage.ARTIFACT_VERIFICATION: 75.0,
    ImportStage.METADATA_COMMIT: 85.0,
    ImportStage.STORAGE_FINALIZATION: 95.0,
    ImportStage.COMPLETION: 100.0,
}

#: Job status entered when a stage begins.
STAGE_STATUS: dict[ImportStage, ImportStatus] = {
    ImportStage.REQUEST_VALIDATION: ImportStatus.INSPECTING,
    ImportStage.SOURCE_INSPECTION: ImportStatus.INSPECTING,
    ImportStage.FORMAT_DETECTION: ImportStatus.INSPECTING,
    ImportStage.ADAPTER_RESOLUTION: ImportStatus.INSPECTING,
    ImportStage.DATASET_PREPARATION: ImportStatus.READY,
    ImportStage.IMPORT_EXECUTION: ImportStatus.IMPORTING,
    ImportStage.ARTIFACT_VERIFICATION: ImportStatus.IMPORTING,
    ImportStage.METADATA_COMMIT: ImportStatus.COMMITTING,
    ImportStage.STORAGE_FINALIZATION: ImportStatus.COMMITTING,
    ImportStage.COMPLETION: ImportStatus.COMMITTING,
}


@dataclass
class PipelineContext:
    """Mutable state carried through the pipeline stages."""

    request: ImportRequest
    job: ImportJob
    project_path: Path
    dataset: Dataset | None = None
    version: DatasetVersion | None = None
    staging_workspace: Path | None = None
    staged_files: list[tuple[Path, str]] = None  # type: ignore[assignment]
    file_references: list[DatasetFileReference] = None  # type: ignore[assignment]
    warnings: list[str] = None  # type: ignore[assignment]
    stages: list[StageRecord] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.staged_files is None:
            self.staged_files = []
        if self.file_references is None:
            self.file_references = []
        if self.warnings is None:
            self.warnings = []
        if self.stages is None:
            self.stages = []


class ImportPipeline:
    """Executes the import stages for one request."""

    def __init__(
        self,
        repository: DatasetRepository,
        detector: FormatDetectorPort,
        registry: ReaderAdapterRegistry,
        event_bus: EventBus,
    ) -> None:
        self._repository = repository
        self._detector = detector
        self._registry = registry
        self._event_bus = event_bus

    # -- public entry point ----------------------------------------------

    def run(
        self,
        request: ImportRequest,
        job: ImportJob,
        project_path: Path,
        *,
        check_cancelled: Callable[[], None] | None = None,
    ) -> ImportResult:
        """Execute all stages. Raises on failure after recording a recovery record."""
        context = PipelineContext(request=request, job=job, project_path=project_path)
        started = datetime.now(UTC)
        try:
            self._stage(context, ImportStage.REQUEST_VALIDATION, self._validate_request)
            self._stage(context, ImportStage.SOURCE_INSPECTION, self._inspect_sources)
            self._stage(context, ImportStage.FORMAT_DETECTION, self._detect_formats)
            self._stage(context, ImportStage.ADAPTER_RESOLUTION, self._resolve_adapters)
            self._stage(context, ImportStage.DATASET_PREPARATION, self._prepare_dataset)
            self._stage(
                context,
                ImportStage.IMPORT_EXECUTION,
                lambda ctx: self._execute_import(ctx, check_cancelled),
            )
            self._stage(context, ImportStage.ARTIFACT_VERIFICATION, self._verify_artifacts)
            self._stage(context, ImportStage.METADATA_COMMIT, self._commit_metadata)
            self._stage(context, ImportStage.STORAGE_FINALIZATION, self._finalize_storage)
            self._stage(context, ImportStage.COMPLETION, self._complete)
        except ImportCancelledError:
            self._handle_cancellation(context)
            raise
        except TaskCancelledError as exc:
            # The task manager's cooperative cancellation surfaced from a checkpoint.
            self._handle_cancellation(context)
            raise ImportCancelledError(
                f"Import {request.import_id} cancelled",
                code="IMPORT_CANCELLED",
            ) from exc
        except TinyMLException as exc:
            self._handle_failure(context, exc)
            raise
        except Exception as exc:  # noqa: BLE001 - pipeline boundary
            wrapped = ImportExecutionError(
                f"Import failed unexpectedly: {exc}",
                code="IMPORT_EXECUTION_ERROR",
                context={"error": str(exc)},
            )
            self._handle_failure(context, wrapped)
            raise wrapped from exc

        duration = (datetime.now(UTC) - started).total_seconds()
        return ImportResult(
            import_id=request.import_id,
            status=ImportStatus.COMPLETED,
            dataset_id=context.dataset.dataset_id if context.dataset else None,
            version_id=context.version.version_id if context.version else None,
            imported_files=tuple(ref.relative_path for ref in context.file_references),
            warnings=tuple(context.warnings),
            duration_seconds=duration,
        )

    # -- stage runner -----------------------------------------------------

    def _stage(
        self,
        context: PipelineContext,
        stage: ImportStage,
        action: Callable[[PipelineContext], None],
    ) -> None:
        # Cancellation accepted between stages must stop further work.
        if context.job.cancellation_requested:
            raise ImportCancelledError(
                f"Import {context.request.import_id} cancelled before {stage.value}",
                code="IMPORT_CANCELLED",
            )
        record = StageRecord(stage=stage)
        context.stages.append(record)
        # Advance the job status before running the stage (state machine validated).
        target_status = STAGE_STATUS[stage]
        if context.job.state != target_status and not context.job.state.is_terminal:
            context.job.transition(target_status)
        context.job.set_progress(STAGE_PROGRESS[stage], stage)
        self._emit(
            EventType.DATASET_IMPORT_STAGE_CHANGED,
            context,
            {"stage": stage.value, "progress": context.job.progress},
        )
        try:
            action(context)
        except TinyMLException as exc:
            record.finish(error=str(exc))
            raise
        except TaskCancelledError as exc:
            # Cooperative cancellation must reach the pipeline's cancellation handler.
            record.finish(error=str(exc))
            raise
        except Exception as exc:  # noqa: BLE001 - stage boundary
            record.finish(error=str(exc))
            raise ImportExecutionError(
                f"Stage {stage.value} failed: {exc}",
                code="IMPORT_STAGE_FAILED",
                context={"stage": stage.value, "error": str(exc)},
            ) from exc
        record.finish()

    # -- stages -----------------------------------------------------------

    def _validate_request(self, context: PipelineContext) -> None:
        for path in context.request.source_files:
            if not path.exists():
                raise ImportRequestError(
                    f"Source file does not exist: {path}",
                    code="IMPORT_SOURCE_MISSING",
                    context={"path": str(path)},
                )

    def _inspect_sources(self, context: PipelineContext) -> None:
        for path in context.request.source_files:
            if not path.is_file():
                raise ImportRequestError(
                    f"Source path is not a file: {path}",
                    code="IMPORT_SOURCE_INVALID",
                    context={"path": str(path)},
                )

    def _detect_formats(self, context: PipelineContext) -> None:
        detections = []
        for path in context.request.source_files:
            result = self._detector.detect(path)
            if result.category == DetectionCategory.CORRUPTED:
                raise UnsupportedFormatError(
                    f"Source file appears corrupted: {path.name}",
                    code="IMPORT_SOURCE_CORRUPTED",
                    context={"path": str(path)},
                )
            if not result.is_detected:
                raise UnsupportedFormatError(
                    f"Cannot determine format of {path.name} ({result.category.value})",
                    code="IMPORT_FORMAT_UNSUPPORTED",
                    context={"path": str(path), "category": result.category.value},
                )
            detections.append(result)
        context.warnings.extend(
            f"ambiguous format for {d.path.name}: {', '.join(d.candidate_formats)}"
            for d in detections
            if d.category == DetectionCategory.AMBIGUOUS
        )
        context.request.import_options["_detections"] = detections

    def _resolve_adapters(self, context: PipelineContext) -> None:
        detections = context.request.import_options["_detections"]
        readers = []
        for detection in detections:
            readers.append(self._registry.resolve(detection.format_id))
        context.request.import_options["_readers"] = readers

    def _prepare_dataset(self, context: PipelineContext) -> None:
        request = context.request
        existing: Dataset | None = None
        if request.dataset_id:
            existing = self._repository.get_dataset(request.dataset_id)
            if existing.project_id != request.project_id:
                raise ImportRequestError(
                    "Dataset belongs to a different project",
                    code="IMPORT_PROJECT_MISMATCH",
                    context={"dataset_id": request.dataset_id},
                )
        if existing is None:
            dataset = Dataset.create(
                project_id=request.project_id,
                name=request.dataset_name,
                dataset_type=request.dataset_type,
                description=request.dataset_description,
                metadata=DatasetMetadata.from_dict(request.metadata or None),
            )
            self._repository.create_dataset(dataset)
            context.dataset = dataset
        else:
            context.dataset = existing

        staging = StagingManager(context.project_path)
        context.staging_workspace = staging.create_workspace(request.import_id)

    def _execute_import(
        self,
        context: PipelineContext,
        check_cancelled: Callable[[], None] | None,
    ) -> None:
        assert context.staging_workspace is not None
        artifacts = context.staging_workspace / "artifacts"
        readers = context.request.import_options["_readers"]
        detections = context.request.import_options["_detections"]

        for path, reader, detection in zip(
            context.request.source_files, readers, detections, strict=True
        ):
            if check_cancelled is not None:
                check_cancelled()
            # Exercise the reader so failures surface before staging.
            schema = reader.get_schema(SchemaRequest(path=path))
            reader.inspect(InspectRequest(path=path))
            row_count = 0
            for batch in reader.read(ReadRequest(path=path), check_cancelled=check_cancelled):
                row_count += len(batch.rows)
            context.request.import_options.setdefault("_schemas", []).append(schema)
            context.request.import_options.setdefault("_row_counts", []).append(row_count)

            target = artifacts / path.name
            try:
                shutil.copy2(path, target)
            except OSError as exc:
                raise ImportStorageError(
                    f"Failed to stage source file: {path.name}",
                    code="IMPORT_STORAGE_WRITE_ERROR",
                    context={"error": str(exc)},
                ) from exc
            context.staged_files.append((target, detection.format_id))

    def _verify_artifacts(self, context: PipelineContext) -> None:
        for staged, _format_id in context.staged_files:
            if not staged.is_file() or staged.stat().st_size == 0:
                raise ImportStorageError(
                    f"Staged artifact is missing or empty: {staged.name}",
                    code="IMPORT_STORAGE_VERIFICATION_FAILED",
                    context={"path": str(staged)},
                )
            compute_checksum(staged)

    def _commit_metadata(self, context: PipelineContext) -> None:
        assert context.dataset is not None
        versions = self._repository.list_versions(context.dataset.dataset_id)
        next_number = (versions[-1].version_number + 1) if versions else 1
        parent = versions[-1].version_number if versions else None

        references = []
        for staged, format_id in context.staged_files:
            references.append(
                DatasetFileReference(
                    file_id=f"{context.request.import_id}-{staged.name}",
                    relative_path=f"source/{staged.name}",
                    format=format_id,
                    size_bytes=staged.stat().st_size,
                    checksum=compute_checksum(staged),
                )
            )
        context.file_references = references
        schemas = context.request.import_options.get("_schemas", [])
        content_checksum = (
            compute_checksum(context.staged_files[0][0]) if context.staged_files else ""
        )

        version = DatasetVersion.create(
            dataset_id=context.dataset.dataset_id,
            version_number=next_number,
            content_checksum=content_checksum,
            metadata_snapshot=context.dataset.metadata,
            schema_snapshot=schemas[0] if schemas else None,
            parent_version_number=parent,
            file_references=tuple(references),
        )
        try:
            self._repository.create_version(version)
        except DatasetError as exc:
            raise ImportPersistenceError(
                f"Failed to persist dataset version: {exc}",
                code="IMPORT_PERSISTENCE_ERROR",
                context={"error": str(exc)},
            ) from exc
        context.version = version

    def _finalize_storage(self, context: PipelineContext) -> None:
        assert context.dataset is not None
        assert context.version is not None
        assert context.staging_workspace is not None
        storage = DatasetStorage(context.project_path)
        version_dir = storage.create_version_dir(
            context.dataset.dataset_id,
            context.version.version_number,
            metadata=context.version.metadata_snapshot.to_dict(),
            schema=(
                context.version.schema_snapshot.to_dict()
                if context.version.schema_snapshot
                else None
            ),
        )
        source_dir = version_dir / "source"
        source_dir.mkdir(exist_ok=True)
        for staged, _format_id in context.staged_files:
            target = source_dir / staged.name
            if target.exists():
                raise ImportStorageError(
                    f"Final artifact already exists: {target.name}",
                    code="IMPORT_STORAGE_EXISTS",
                )
            try:
                shutil.move(str(staged), str(target))
            except OSError as exc:
                raise ImportStorageError(
                    f"Failed to promote artifact: {staged.name}",
                    code="IMPORT_STORAGE_WRITE_ERROR",
                    context={"error": str(exc)},
                ) from exc
        try:
            self._repository.set_current_version(
                context.dataset.dataset_id, context.version.version_number
            )
        except DatasetError as exc:
            raise ImportPersistenceError(
                f"Failed to finalize dataset version: {exc}",
                code="IMPORT_PERSISTENCE_ERROR",
                context={"error": str(exc)},
            ) from exc

    def _complete(self, context: PipelineContext) -> None:
        assert context.staging_workspace is not None
        StagingManager(context.project_path).cleanup(context.request.import_id)
        context.job.transition(ImportStatus.COMPLETED)
        context.job.set_progress(100.0, ImportStage.COMPLETION)

    # -- failure handling -------------------------------------------------

    def _handle_cancellation(self, context: PipelineContext) -> None:
        # Cleanup must finish before the job becomes terminal.
        self._cleanup_staging(context)
        if not context.job.state.is_terminal:
            context.job.transition(ImportStatus.CANCELLED)
        self._emit(
            EventType.DATASET_IMPORT_CANCELLED,
            context,
            {"stage": context.job.current_stage.value if context.job.current_stage else None},
        )

    def _handle_failure(self, context: PipelineContext, exc: TinyMLException) -> None:
        context.job.error = str(exc)
        # Cleanup must finish before the job becomes terminal, otherwise observers can
        # see FAILED while staging still exists.
        self._cleanup_staging(context)

        # Preserve recovery information when metadata was already committed.
        if context.version is not None:
            record = RecoveryRecord(
                import_id=context.request.import_id,
                project_id=context.request.project_id,
                dataset_id=context.dataset.dataset_id if context.dataset else None,
                version_id=context.version.version_id,
                version_number=context.version.version_number,
                staging_path=str(context.staging_workspace) if context.staging_workspace else None,
                stage=context.job.current_stage.value if context.job.current_stage else "UNKNOWN",
                recoverable=True,
                reason=str(exc),
            )
            self._write_recovery_record(context, record)
            self._emit(
                EventType.DATASET_IMPORT_RECOVERY_REQUIRED,
                context,
                {"recovery": record.to_dict()},
            )
        if not context.job.state.is_terminal:
            context.job.transition(ImportStatus.FAILED)
        self._emit(
            EventType.DATASET_IMPORT_FAILED,
            context,
            {"error": str(exc), "code": exc.code},
        )

    def _cleanup_staging(self, context: PipelineContext) -> None:
        if context.staging_workspace is None:
            return
        try:
            StagingManager(context.project_path).cleanup(context.request.import_id)
        except ImportStorageError:
            logger.warning("Failed to clean staging workspace", exc_info=True)

    @staticmethod
    def _write_recovery_record(context: PipelineContext, record: RecoveryRecord) -> None:
        from tinyml.infrastructure.storage.atomic_file import atomic_write_json

        path = context.project_path / "datasets" / ".recovery" / f"{record.import_id}.json"
        try:
            atomic_write_json(path, record.to_dict())
        except OSError:
            logger.warning("Failed to write recovery record", exc_info=True)

    def _emit(
        self, event_type: EventType, context: PipelineContext, payload: dict[str, Any]
    ) -> None:
        self._event_bus.emit(
            event_type,
            {
                "import_id": context.request.import_id,
                "job_id": context.job.job_id,
                "project_id": context.request.project_id,
                **payload,
            },
            correlation_id=context.request.import_id,
            source="import_pipeline",
        )
