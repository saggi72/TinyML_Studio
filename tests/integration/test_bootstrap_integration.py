"""Integration tests: bootstrap, project lifecycle, services and events."""

from __future__ import annotations

from pathlib import Path

import pytest

from tinyml.application.project.project_manager import ProjectManager
from tinyml.core.bootstrap import bootstrap, shutdown
from tinyml.core.events.event_types import EventType
from tinyml.core.tasks.task_manager import TaskManager
from tinyml.infrastructure.config.config_manager import ConfigManager
from tinyml.infrastructure.database.database import Database


def test_bootstrap_registers_all_services(data_dir: Path) -> None:
    result = bootstrap(data_dir)

    try:
        context = result.context
        for service_type in (
            ConfigManager,
            Database,
            TaskManager,
            ProjectManager,
        ):
            assert context.services.contains(service_type)
        assert context.event_bus.history
        types = [e.event_type for e in context.event_bus.history]
        assert EventType.APPLICATION_STARTED in types
    finally:
        shutdown(result.context)


def test_bootstrap_creates_directories(data_dir: Path) -> None:
    result = bootstrap(data_dir)
    try:
        assert result.paths.config_dir.is_dir()
        assert result.paths.log_dir.is_dir()
        assert result.paths.database_path.is_file()
    finally:
        shutdown(result.context)


def test_bootstrap_shutdown_emits_event(data_dir: Path) -> None:
    result = bootstrap(data_dir)
    shutdown(result.context)

    types = [e.event_type for e in result.context.event_bus.history]
    assert EventType.APPLICATION_SHUTDOWN in types


def test_log_records_are_forwarded_to_event_bus(data_dir: Path) -> None:
    import logging

    result = bootstrap(data_dir)
    try:
        logging.getLogger("tinyml.integration_test").info("forwarded log line")

        log_events = [
            e for e in result.context.event_bus.history if e.event_type == EventType.LOG_MESSAGE
        ]
        assert any("forwarded log line" in e.payload["message"] for e in log_events)
    finally:
        shutdown(result.context)


def test_project_create_save_close_open(data_dir: Path, project_dir: Path) -> None:
    result = bootstrap(data_dir)
    try:
        manager: ProjectManager = result.context.services.resolve(ProjectManager)

        manager.create(project_dir, "Integration Demo", description="integration")
        manager.save()
        manager.close()
        assert manager.current_project is None

        reopened = manager.open(project_dir)
        assert reopened.project_name == "Integration Demo"
        assert reopened.metadata.description == "integration"
    finally:
        shutdown(result.context)


def test_task_manager_to_event_bus(data_dir: Path) -> None:
    result = bootstrap(data_dir)
    try:
        task_manager: TaskManager = result.context.services.resolve(TaskManager)
        seen: list[str] = []
        result.context.event_bus.subscribe("*", lambda e: seen.append(e.event_type))

        task = task_manager.submit("demo", "integration task", lambda ctx: "done")
        assert task_manager.wait_for_done(10_000)

        assert task.state.value == "COMPLETED"
        assert EventType.TASK_STARTED in seen
        assert EventType.TASK_COMPLETED in seen
    finally:
        shutdown(result.context)


def test_configuration_drives_service_initialization(data_dir: Path) -> None:
    data_dir.mkdir(parents=True)
    (data_dir / "config" / "config.yaml").parent.mkdir(parents=True)
    (data_dir / "config" / "config.yaml").write_text(
        "schema_version: 1\ntask_max_threads: 2\nlogging:\n  level: WARNING\n"
    )

    result = bootstrap(data_dir)
    try:
        assert result.config.task_max_threads == 2
        assert result.config.logging.level == "WARNING"
    finally:
        shutdown(result.context)


def test_workflow_service_roundtrip(data_dir: Path, tmp_path: Path) -> None:
    from tinyml.application.workflow.workflow_service import WorkflowService
    from tinyml.domain.workflow.graph import PortDataType, WorkflowEdge, WorkflowNode, WorkflowPort

    result = bootstrap(data_dir)
    try:
        service: WorkflowService = result.context.services.resolve(WorkflowService)
        workflow = service.create("Integration Workflow")
        workflow.add_node(
            WorkflowNode(
                node_id="a",
                node_type="input",
                output_ports=[WorkflowPort("out", PortDataType.DATASET)],
            )
        )
        workflow.add_node(
            WorkflowNode(
                node_id="b",
                node_type="train",
                input_ports=[WorkflowPort("in", PortDataType.DATASET)],
            )
        )
        workflow.add_edge(WorkflowEdge("a", "out", "b", "in"))

        path = tmp_path / "workflow.json"
        service.save(workflow, path)
        loaded = service.load(path)

        assert loaded.workflow_id == workflow.workflow_id
        assert len(loaded.nodes) == 2
    finally:
        shutdown(result.context)


def test_hardware_profile_to_registry(data_dir: Path) -> None:
    from tinyml.application.hardware.hardware_service import HardwareService
    from tinyml.domain.hardware.profile import HardwareCategory

    result = bootstrap(data_dir)
    try:
        service: HardwareService = result.context.services.resolve(HardwareService)
        profiles_dir = Path(__file__).resolve().parents[2] / "profiles"

        loaded = service.load_directory(profiles_dir / "mcu")

        assert len(loaded) >= 2
        assert service.list_profiles(HardwareCategory.MCU)
        assert service.get_profile(loaded[0].target_id) == loaded[0]
    finally:
        shutdown(result.context)


def test_deployment_interface_compatibility_result(data_dir: Path) -> None:
    from tinyml.application.deployment.deployment_service import DeploymentService
    from tinyml.domain.deployment.contracts import DeploymentMode, DeploymentRequest
    from tinyml.domain.deployment.results import CompatibilityStatus

    result = bootstrap(data_dir)
    try:
        service: DeploymentService = result.context.services.resolve(DeploymentService)
        request = DeploymentRequest(model_id="m", target_id="t", mode=DeploymentMode.MODEL_EXPORT)

        assert service.check_compatibility(request) == CompatibilityStatus.NOT_IMPLEMENTED
        outcome = service.request_deployment(request)
        assert outcome.ok is False
        assert outcome.status == CompatibilityStatus.NOT_IMPLEMENTED.value
    finally:
        shutdown(result.context)


def test_bootstrap_failure_is_wrapped(tmp_path: Path) -> None:
    from tinyml.core.exceptions import ApplicationError

    blocker = tmp_path / "blocked"
    blocker.write_text("a file where a directory is expected")

    with pytest.raises(ApplicationError):
        bootstrap(blocker)
