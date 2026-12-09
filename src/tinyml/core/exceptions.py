"""Exception hierarchy for TinyML Studio.

Every error raised by the application derives from :class:`TinyMLException` so the GUI and
the bootstrap sequence can present user-friendly messages while the full technical detail
stays in the log.
"""

from __future__ import annotations

from typing import Any


class TinyMLException(Exception):
    """Base exception for all TinyML Studio errors."""

    default_code = "TINYML_ERROR"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.context = context or {}

    def __str__(self) -> str:
        if self.context:
            return f"[{self.code}] {self.message} ({self.context})"
        return f"[{self.code}] {self.message}"


class ApplicationError(TinyMLException):
    """Failure during application bootstrap or lifecycle."""

    default_code = "APPLICATION_ERROR"


class ConfigurationError(TinyMLException):
    """Invalid or unreadable configuration."""

    default_code = "CONFIGURATION_ERROR"


class ProjectError(TinyMLException):
    """Project creation, loading, saving or validation failure."""

    default_code = "PROJECT_ERROR"


class DatabaseError(TinyMLException):
    """Database initialization or persistence failure."""

    default_code = "DATABASE_ERROR"


class PluginError(TinyMLException):
    """Plugin manifest or registry failure."""

    default_code = "PLUGIN_ERROR"


class WorkflowError(TinyMLException):
    """Workflow graph validation or serialization failure."""

    default_code = "WORKFLOW_ERROR"


class HardwareProfileError(TinyMLException):
    """Hardware target profile loading, validation or registry failure."""

    default_code = "HARDWARE_PROFILE_ERROR"


class HardwareHierarchyError(TinyMLException):
    """Hardware hierarchy (architecture/family/chip/board/target) failure."""

    default_code = "HARDWARE_HIERARCHY_ERROR"


class DeploymentError(TinyMLException):
    """Deployment contract or adapter registry failure."""

    default_code = "DEPLOYMENT_ERROR"


class TaskError(TinyMLException):
    """Background task management failure."""

    default_code = "TASK_ERROR"


class ModelArtifactError(TinyMLException):
    """Model artifact, version, inspection or contract failure."""

    default_code = "MODEL_ARTIFACT_ERROR"


class RuntimeErrorBase(TinyMLException):
    """Runtime adapter, descriptor or compatibility failure.

    Named ``RuntimeErrorBase`` to avoid shadowing the builtin ``RuntimeError``.
    """

    default_code = "RUNTIME_ERROR"


class ModelInspectionError(ModelArtifactError):
    """Model inspection failure."""

    default_code = "MODEL_INSPECTION_ERROR"


class ModelContractError(ModelArtifactError):
    """Preprocessing/postprocessing/deployment contract failure."""

    default_code = "MODEL_CONTRACT_ERROR"


class DatasetError(TinyMLException):
    """Dataset domain, repository or storage failure."""

    default_code = "DATASET_ERROR"


class ImportErrorBase(TinyMLException):
    """Base for all import engine errors (named to avoid shadowing builtin ImportError)."""

    default_code = "IMPORT_ERROR"


class ImportRequestError(ImportErrorBase):
    """Invalid import request."""

    default_code = "IMPORT_REQUEST_ERROR"


class SourceFileError(ImportErrorBase):
    """Source file missing, unreadable or inaccessible."""

    default_code = "IMPORT_SOURCE_FILE_ERROR"


class FormatDetectionError(ImportErrorBase):
    """Format detection failed."""

    default_code = "IMPORT_FORMAT_DETECTION_ERROR"


class UnsupportedFormatError(ImportErrorBase):
    """Detected format has no available reader."""

    default_code = "IMPORT_UNSUPPORTED_FORMAT"


class AdapterNotFoundError(ImportErrorBase):
    """No reader adapter registered for a format."""

    default_code = "IMPORT_ADAPTER_NOT_FOUND"


class AdapterDependencyError(ImportErrorBase):
    """Reader adapter dependency is missing."""

    default_code = "IMPORT_ADAPTER_DEPENDENCY"


class ImportExecutionError(ImportErrorBase):
    """Import pipeline execution failure."""

    default_code = "IMPORT_EXECUTION_ERROR"


class ImportCancelledError(ImportErrorBase):
    """Import was cancelled."""

    default_code = "IMPORT_CANCELLED"


class ImportStorageError(ImportErrorBase):
    """Staging or artifact storage failure."""

    default_code = "IMPORT_STORAGE_ERROR"


class ImportPersistenceError(ImportErrorBase):
    """Dataset/version persistence failure during import."""

    default_code = "IMPORT_PERSISTENCE_ERROR"


class ImportRecoveryError(ImportErrorBase):
    """Recovery inspection or recovery action failure."""

    default_code = "IMPORT_RECOVERY_ERROR"
