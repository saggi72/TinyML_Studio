"""Application bootstrap: the single composition root.

Startup order (deterministic and testable):

1. Resolve application paths.
2. Initialize logging.
3. Load and validate configuration.
4. Initialize the database.
5. Create the application context (event bus + service registry).
6. Register infrastructure, repositories and application services.
7. Emit ``application.started``.

This module is the only ``core`` module allowed to import infrastructure, application
and adapter modules at runtime (enforced by an architecture test).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from tinyml import __version__
from tinyml.adapters.hardware.profile_loader import HardwareProfileLoader
from tinyml.adapters.plugins.manifest_loader import PluginManifestLoader
from tinyml.adapters.runtime.native_c import NativeCAdapter
from tinyml.adapters.runtime.tflite_micro import TfliteMicroAdapter
from tinyml.adapters.workflow.json_serializer import JsonWorkflowSerializer
from tinyml.application.deployment.deployment_service import DeploymentService
from tinyml.application.hardware.capability_service import CapabilityService
from tinyml.application.hardware.hardware_service import HardwareService
from tinyml.application.hardware.target_profile_manager import TargetProfileManager
from tinyml.application.importing.import_service import ImportService
from tinyml.application.model_artifact.contract_validator import ContractValidator
from tinyml.application.model_artifact.deployment_contract_service import (
    DeploymentContractService,
)
from tinyml.application.model_artifact.model_artifact_manager import ModelArtifactManager
from tinyml.application.model_artifact.model_inspection_service import ModelInspectionService
from tinyml.application.model_artifact.model_version_service import ModelVersionService
from tinyml.application.model_artifact.preprocessing_contract_service import (
    PostprocessingContractService,
    PreprocessingContractService,
)
from tinyml.application.project.project_manager import ProjectManager
from tinyml.application.runtime.compatibility_evaluator import CompatibilityEvaluator
from tinyml.application.runtime.runtime_service import RuntimeService
from tinyml.application.workflow.workflow_service import WorkflowService
from tinyml.core.application_context import ApplicationContext
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import ApplicationError, TinyMLException
from tinyml.core.logging.logging_config import EventBusLogHandler, LoggingConfig, setup_logging
from tinyml.core.tasks.task_manager import TaskManager
from tinyml.domain.deployment.registry import DeploymentAdapterRegistry
from tinyml.domain.hardware.registry import HardwareProfileRegistry
from tinyml.domain.hardware.resolver import CapabilityResolver
from tinyml.domain.hardware.validation import TargetProfileValidator
from tinyml.domain.importing.registry import ReaderAdapterRegistry
from tinyml.domain.model_artifact.inspector import ModelInspectorRegistry
from tinyml.domain.runtime.registry import RuntimeAdapterRegistry
from tinyml.infrastructure.config.config_manager import ConfigManager
from tinyml.infrastructure.config.schema import AppConfig
from tinyml.infrastructure.database.database import Database
from tinyml.infrastructure.importing.format_detector import FileFormatDetector
from tinyml.infrastructure.model_artifact.inspectors.native_manifest import (
    NativeManifestInspector,
)
from tinyml.infrastructure.model_artifact.inspectors.onnx import OnnxInspector
from tinyml.infrastructure.repositories.dataset_repository import SqliteDatasetRepository
from tinyml.infrastructure.repositories.hardware_repository import SqliteHardwareRepository
from tinyml.infrastructure.repositories.model_artifact_repository import (
    SqliteModelArtifactRepository,
)
from tinyml.infrastructure.repositories.project_repository import FileProjectRepository
from tinyml.infrastructure.repositories.runtime_repository import SqliteRuntimeRepository
from tinyml.infrastructure.storage.paths import AppPaths
from tinyml.plugins.plugin_registry import PluginRegistry

logger = logging.getLogger("tinyml.bootstrap")


@dataclass
class BootstrapResult:
    """Objects produced by the bootstrap sequence."""

    context: ApplicationContext
    config: AppConfig
    paths: AppPaths
    database: Database


def _log_level(name: str) -> int:
    level = logging.getLevelName(name.upper())
    return level if isinstance(level, int) else logging.INFO


def bootstrap(data_dir: Path | None = None) -> BootstrapResult:
    """Run the startup sequence and return the initialized application context."""
    try:
        # 1. Paths
        paths = AppPaths.resolve(data_dir)
        paths.ensure_directories()

        # 2. Logging (console first; file handler added after config load)
        setup_logging(LoggingConfig(log_dir=paths.log_dir))
        logger.info("TinyML Studio %s starting", __version__)

        # 3. Configuration
        config_manager = ConfigManager(paths.config_dir)
        config = config_manager.load()
        setup_logging(
            LoggingConfig(
                level=_log_level(config.logging.level),
                log_dir=paths.log_dir,
                max_bytes=config.logging.max_bytes,
                backup_count=config.logging.backup_count,
                console=config.logging.console,
            )
        )
        logger.info("Configuration loaded from %s", config_manager.config_path)

        # 4. Database
        database = Database(paths.database_path)
        database.initialize()
        logger.info("Database initialized at %s", paths.database_path)

        # 5. Application context
        context = ApplicationContext(config=config, paths=paths)

        # 5b. Forward log records to the event bus so the GUI log panel receives them.
        log_handler = EventBusLogHandler(
            lambda level, message: context.event_bus.emit(
                EventType.LOG_MESSAGE,
                {"level": level, "message": message},
                source="logging",
            )
        )
        log_handler.setFormatter(logging.Formatter("%(name)s: %(message)s"))
        logging.getLogger("tinyml").addHandler(log_handler)
        context.register_shutdown_callback(
            lambda: logging.getLogger("tinyml").removeHandler(log_handler)
        )

        # 6. Services
        task_manager = TaskManager(context.event_bus, max_threads=config.task_max_threads)
        project_repository = FileProjectRepository()
        project_manager = ProjectManager(project_repository, context.event_bus)
        workflow_service = WorkflowService(JsonWorkflowSerializer(), context.event_bus)
        hardware_registry = HardwareProfileRegistry()
        hardware_service = HardwareService(
            hardware_registry, HardwareProfileLoader(), context.event_bus
        )
        deployment_registry = DeploymentAdapterRegistry()
        deployment_service = DeploymentService(deployment_registry, context.event_bus)
        plugin_registry = PluginRegistry()
        dataset_repository = SqliteDatasetRepository(database)
        # M04: import engine. No production readers are registered in M04 (M05 adds them).
        reader_registry = ReaderAdapterRegistry()
        format_detector = FileFormatDetector()
        import_service = ImportService(
            dataset_repository,
            format_detector,
            reader_registry,
            task_manager,
            context.event_bus,
        )
        # ADP-M01: hardware hierarchy (target profile & capability system).
        hardware_hierarchy_repository = SqliteHardwareRepository(database)
        target_profile_validator = TargetProfileValidator()
        target_profile_manager = TargetProfileManager(
            hardware_hierarchy_repository, target_profile_validator, context.event_bus
        )
        capability_resolver = CapabilityResolver()
        capability_service = CapabilityService(capability_resolver, context.event_bus)
        # ADP-M02: model artifact & deployment contract.
        model_repository = SqliteModelArtifactRepository(database)
        model_inspector_registry = ModelInspectorRegistry()
        model_inspector_registry.register(NativeManifestInspector())
        model_inspector_registry.register(OnnxInspector())
        contract_validator = ContractValidator()
        model_artifact_manager = ModelArtifactManager(model_repository, context.event_bus)
        model_inspection_service = ModelInspectionService(
            model_repository, model_inspector_registry, context.event_bus
        )
        preprocessing_contract_service = PreprocessingContractService(
            model_repository, contract_validator, context.event_bus
        )
        postprocessing_contract_service = PostprocessingContractService(
            model_repository, contract_validator, context.event_bus
        )
        deployment_contract_service = DeploymentContractService(
            model_repository, contract_validator, context.event_bus
        )
        model_version_service = ModelVersionService(model_repository)
        # ADP-M03: runtime adapter framework.
        runtime_repository = SqliteRuntimeRepository(database)
        runtime_registry = RuntimeAdapterRegistry()
        runtime_registry.register(TfliteMicroAdapter(model_inspector_registry))
        runtime_registry.register(NativeCAdapter(model_inspector_registry))
        compatibility_evaluator = CompatibilityEvaluator(capability_service)
        runtime_service = RuntimeService(
            runtime_registry,
            compatibility_evaluator,
            model_repository,
            hardware_hierarchy_repository,
            runtime_repository,
            context.event_bus,
        )

        context.services.register(ConfigManager, config_manager)
        context.services.register(AppConfig, config)
        context.services.register(AppPaths, paths)
        context.services.register(Database, database)
        context.services.register(TaskManager, task_manager)
        context.services.register(FileProjectRepository, project_repository)
        context.services.register(ProjectManager, project_manager)
        context.services.register(WorkflowService, workflow_service)
        context.services.register(HardwareProfileRegistry, hardware_registry)
        context.services.register(HardwareService, hardware_service)
        context.services.register(DeploymentAdapterRegistry, deployment_registry)
        context.services.register(DeploymentService, deployment_service)
        context.services.register(PluginRegistry, plugin_registry)
        context.services.register(PluginManifestLoader, PluginManifestLoader())
        context.services.register(SqliteDatasetRepository, dataset_repository)
        context.services.register(ReaderAdapterRegistry, reader_registry)
        context.services.register(FileFormatDetector, format_detector)
        context.services.register(ImportService, import_service)
        context.services.register(SqliteHardwareRepository, hardware_hierarchy_repository)
        context.services.register(TargetProfileValidator, target_profile_validator)
        context.services.register(TargetProfileManager, target_profile_manager)
        context.services.register(CapabilityResolver, capability_resolver)
        context.services.register(CapabilityService, capability_service)
        context.services.register(SqliteModelArtifactRepository, model_repository)
        context.services.register(ModelInspectorRegistry, model_inspector_registry)
        context.services.register(ContractValidator, contract_validator)
        context.services.register(ModelArtifactManager, model_artifact_manager)
        context.services.register(ModelInspectionService, model_inspection_service)
        context.services.register(PreprocessingContractService, preprocessing_contract_service)
        context.services.register(PostprocessingContractService, postprocessing_contract_service)
        context.services.register(DeploymentContractService, deployment_contract_service)
        context.services.register(ModelVersionService, model_version_service)
        context.services.register(SqliteRuntimeRepository, runtime_repository)
        context.services.register(RuntimeAdapterRegistry, runtime_registry)
        context.services.register(CompatibilityEvaluator, compatibility_evaluator)
        context.services.register(RuntimeService, runtime_service)

        # 7. Shutdown hooks (LIFO)
        context.register_shutdown_callback(database.dispose)
        context.register_shutdown_callback(lambda: task_manager.wait_for_done(5_000))

        context.event_bus.emit(
            EventType.APPLICATION_STARTED,
            {"version": __version__},
            source="bootstrap",
        )
        logger.info("Bootstrap complete")
        return BootstrapResult(context=context, config=config, paths=paths, database=database)
    except TinyMLException:
        logger.exception("Bootstrap failed")
        raise
    except Exception as exc:  # noqa: BLE001 - convert unexpected errors at the boundary
        logger.exception("Bootstrap failed with unexpected error")
        raise ApplicationError(
            "Application failed to start",
            code="BOOTSTRAP_ERROR",
            context={"error": str(exc)},
        ) from exc


def shutdown(context: ApplicationContext) -> None:
    """Graceful shutdown: emit the shutdown event, then run cleanup callbacks."""
    logger.info("TinyML Studio shutting down")
    context.event_bus.emit(EventType.APPLICATION_SHUTDOWN, {}, source="bootstrap")
    context.shutdown()
