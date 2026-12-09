"""Event type constants used across the application."""

from __future__ import annotations

from enum import StrEnum


class EventType(StrEnum):
    """Well-known event names.

    Domain events are published synchronously on the publishing thread. Background task
    events are published from worker threads and delivered to GUI subscribers through a
    queued Qt connection (see ``gui.main_window.event_bridge``).
    """

    # Application lifecycle
    APPLICATION_STARTED = "application.started"
    APPLICATION_SHUTDOWN = "application.shutdown"
    APPLICATION_ERROR = "application.error"

    # Project lifecycle
    PROJECT_CREATED = "project.created"
    PROJECT_OPENED = "project.opened"
    PROJECT_CLOSED = "project.closed"
    PROJECT_SAVED = "project.saved"
    PROJECT_RENAMED = "project.renamed"

    # Task lifecycle
    TASK_CREATED = "task.created"
    TASK_STARTED = "task.started"
    TASK_PROGRESS = "task.progress"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"
    TASK_CANCEL_REQUESTED = "task.cancel_requested"
    TASK_CANCELLED = "task.cancelled"

    # Workflow
    WORKFLOW_CREATED = "workflow.created"
    WORKFLOW_VALIDATED = "workflow.validated"

    # Hardware
    HARDWARE_PROFILE_LOADED = "hardware.profile.loaded"

    # Target profile hierarchy (ADP-M01)
    TARGET_PROFILE_CREATED = "target.profile.created"
    TARGET_PROFILE_UPDATED = "target.profile.updated"
    TARGET_PROFILE_DELETED = "target.profile.deleted"
    TARGET_PROFILE_VALIDATED = "target.profile.validated"
    TARGET_PROFILE_IMPORTED = "target.profile.imported"
    TARGET_CAPABILITY_RESOLVED = "target.capability.resolved"

    # Deployment
    DEPLOYMENT_REQUESTED = "deployment.requested"
    DEPLOYMENT_COMPLETED = "deployment.completed"
    DEPLOYMENT_FAILED = "deployment.failed"

    # Model artifact lifecycle (ADP-M02)
    MODEL_ARTIFACT_CREATED = "model.artifact.created"
    MODEL_ARTIFACT_IMPORTED = "model.artifact.imported"
    MODEL_ARTIFACT_INSPECTED = "model.artifact.inspected"
    MODEL_ARTIFACT_VALIDATED = "model.artifact.validated"
    MODEL_VERSION_CREATED = "model.version.created"
    MODEL_CONTRACT_CREATED = "model.contract.created"
    MODEL_CONTRACT_VALIDATED = "model.contract.validated"

    # Runtime adapter framework (ADP-M03)
    RUNTIME_REGISTERED = "runtime.registered"
    RUNTIME_DETECTION_COMPLETED = "runtime.detection.completed"
    COMPATIBILITY_EVALUATED = "compatibility.evaluated"
    COMPATIBILITY_EVALUATION_FAILED = "compatibility.evaluation.failed"

    # Logging / notifications
    LOG_MESSAGE = "log.message"

    # Dataset import lifecycle
    DATASET_IMPORT_REQUESTED = "dataset.import.requested"
    DATASET_IMPORT_STARTED = "dataset.import.started"
    DATASET_IMPORT_STAGE_CHANGED = "dataset.import.stage_changed"
    DATASET_IMPORT_PROGRESS = "dataset.import.progress"
    DATASET_IMPORT_COMPLETED = "dataset.import.completed"
    DATASET_IMPORT_FAILED = "dataset.import.failed"
    DATASET_IMPORT_CANCEL_REQUESTED = "dataset.import.cancel_requested"
    DATASET_IMPORT_CANCELLED = "dataset.import.cancelled"
    DATASET_IMPORT_RECOVERY_REQUIRED = "dataset.import.recovery_required"
