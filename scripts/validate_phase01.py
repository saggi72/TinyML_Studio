"""Independent functional verification script for Phase 01 validation.

This script is NOT part of the project test suite. It performs black-box verification
of runtime behavior to independently confirm the claims in the completion report.
Run: .venv\\Scripts\\python.exe scripts/validate_phase01.py
"""

from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

results: list[dict] = []


def check(check_id: str, description: str, fn) -> None:  # noqa: ANN001
    try:
        detail = fn()
        results.append({"id": check_id, "desc": description, "status": "PASS", "detail": detail})
    except Exception as exc:  # noqa: BLE001
        results.append(
            {
                "id": check_id,
                "desc": description,
                "status": "FAIL",
                "detail": f"{type(exc).__name__}: {exc}",
                "trace": traceback.format_exc(),
            }
        )


def main() -> int:
    from PyQt6.QtWidgets import QApplication

    from tinyml.application.deployment.deployment_service import DeploymentService
    from tinyml.application.hardware.hardware_service import HardwareService
    from tinyml.application.project.project_manager import ProjectManager
    from tinyml.application.workflow.workflow_service import WorkflowService
    from tinyml.core.bootstrap import bootstrap, shutdown
    from tinyml.core.events.event_bus import EventBus
    from tinyml.core.events.event_types import EventType
    from tinyml.core.exceptions import (
        ConfigurationError,
        HardwareProfileError,
        ProjectError,
        WorkflowError,
    )
    from tinyml.core.tasks.task_manager import TaskManager
    from tinyml.domain.deployment.contracts import DeploymentMode, DeploymentRequest
    from tinyml.domain.deployment.results import CompatibilityStatus
    from tinyml.domain.workflow.graph import (
        PortDataType,
        Workflow,
        WorkflowEdge,
        WorkflowNode,
        WorkflowPort,
    )
    from tinyml.infrastructure.config.config_manager import ConfigManager
    from tinyml.infrastructure.repositories.project_repository import FileProjectRepository

    app = QApplication.instance() or QApplication([])
    tmp = Path(tempfile.mkdtemp(prefix="tinyml_validation_"))

    # ---- V03-01: Bootstrap sequence -------------------------------------
    def v0301() -> str:
        result = bootstrap(tmp / "appdata")
        try:
            assert result.context.services.contains(ProjectManager)
            assert result.context.services.contains(TaskManager)
            types = [e.event_type for e in result.context.event_bus.history]
            assert EventType.APPLICATION_STARTED in types
            return f"services={len(result.context.services.keys())}, started_event=yes"
        finally:
            shutdown(result.context)

    check("V03-01", "Bootstrap initializes services and emits application.started", v0301)

    # ---- V03-02: Project persistence across NEW service instances -------
    def v0302() -> str:
        project_path = tmp / "persist_project"
        repo = FileProjectRepository()
        manager1 = ProjectManager(repo, EventBus())
        manager1.create(project_path, "Persistence Test", description="d1")
        manager1.save()
        manager1.close()

        # Simulate application restart: brand-new repository + manager objects.
        manager2 = ProjectManager(FileProjectRepository(), EventBus())
        reopened = manager2.open(project_path)
        assert reopened.project_name == "Persistence Test"
        assert reopened.metadata.description == "d1"
        raw = json.loads((project_path / "project.json").read_text(encoding="utf-8"))
        assert raw["schema_version"] == 1
        return f"reopened={reopened.project_name}, schema={raw['schema_version']}"
    check("V03-02", "Project persists across new service instances (restart simulation)", v0302)

    # ---- V03-03: Corrupted project.json rejected ------------------------
    def v0303() -> str:
        bad = tmp / "corrupt_project"
        bad.mkdir(parents=True)
        (bad / "project.json").write_text("{invalid", encoding="utf-8")
        try:
            FileProjectRepository().load(bad)
        except ProjectError as exc:
            assert exc.code == "PROJECT_CORRUPTED"
            return f"rejected with {exc.code}"
        raise AssertionError("corrupted project was accepted")
    check("V03-03", "Corrupted project.json is rejected with PROJECT_CORRUPTED", v0303)

    # ---- V03-04: Unsupported schema version rejected --------------------
    def v0304() -> str:
        bad = tmp / "schema_project"
        bad.mkdir(parents=True)
        (bad / "project.json").write_text(
            json.dumps(
                {
                    "project_id": "x",
                    "project_name": "X",
                    "created_at": "2026-01-01T00:00:00+00:00",
                    "updated_at": "2026-01-01T00:00:00+00:00",
                    "schema_version": 42,
                }
            ),
            encoding="utf-8",
        )
        try:
            FileProjectRepository().load(bad)
        except ProjectError as exc:
            assert exc.code == "PROJECT_SCHEMA_UNSUPPORTED"
            return f"rejected with {exc.code}"
        raise AssertionError("unsupported schema accepted")
    check("V03-04", "Unsupported project schema version rejected", v0304)

    # ---- V03-05: Config invalid file NOT overwritten --------------------
    def v0305() -> str:
        cfg_dir = tmp / "cfg"
        cfg_dir.mkdir()
        original = "broken: [yaml"
        (cfg_dir / "config.yaml").write_text(original, encoding="utf-8")
        try:
            ConfigManager(cfg_dir).load()
        except ConfigurationError:
            pass
        assert (cfg_dir / "config.yaml").read_text(encoding="utf-8") == original
        return "original file intact after parse failure"
    check("V03-05", "Invalid config parse does not overwrite original file", v0305)

    # ---- V03-06: Event bus subscriber error isolation -------------------
    def v0306() -> str:
        bus = EventBus()
        received: list[str] = []

        def bad(event) -> None:  # noqa: ANN001
            raise RuntimeError("subscriber failure")

        bus.subscribe("test.event", bad)
        bus.subscribe("test.event", lambda e: received.append(e.event_type))
        bus.emit("test.event")
        assert received == ["test.event"]
        return "failing subscriber isolated, healthy subscriber received event"
    check("V03-06", "Event bus isolates failing subscribers", v0306)

    # ---- V03-07: Task cancellation actually stops work ------------------
    def v0307() -> str:
        manager = TaskManager(EventBus(), max_threads=1)
        ticks: list[int] = []

        def body(ctx) -> None:  # noqa: ANN001
            for i in range(500):
                ctx.check_cancelled()
                ticks.append(i)
                time.sleep(0.005)

        task = manager.submit("demo", "cancel test", body)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and task.state.value != "RUNNING":
            app.processEvents()
            time.sleep(0.005)
        manager.cancel(task.task_id)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and task.state.value not in ("CANCELLED", "FAILED"):
            app.processEvents()
            time.sleep(0.005)
        assert task.state.value == "CANCELLED", f"state={task.state.value}"
        assert len(ticks) < 500, "task ran to completion despite cancellation"
        return f"state=CANCELLED after {len(ticks)} ticks (of 500)"
    check("V03-07", "Task cancellation stops work cooperatively", v0307)

    # ---- V03-08: Task failure propagates --------------------------------
    def v0308() -> str:
        manager = TaskManager(EventBus(), max_threads=1)

        def body(ctx) -> None:  # noqa: ANN001
            raise ValueError("intentional")

        task = manager.submit("demo", "fail test", body)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and task.state.value not in ("FAILED", "COMPLETED"):
            app.processEvents()
            time.sleep(0.005)
        assert task.state.value == "FAILED"
        assert task.error == "intentional"
        return f"state=FAILED, error={task.error!r}"
    check("V03-08", "Task failure is captured with error message", v0308)

    # ---- V03-09: Workflow serialize/deserialize fidelity ----------------
    def v0309() -> str:
        service = WorkflowService(__import__(
            "tinyml.adapters.workflow.json_serializer", fromlist=["JsonWorkflowSerializer"]
        ).JsonWorkflowSerializer(), EventBus())
        wf = service.create("Validation WF")
        wf.add_node(WorkflowNode("a", "input", output_ports=[WorkflowPort("out", PortDataType.DATASET)]))
        wf.add_node(WorkflowNode("b", "train", input_ports=[WorkflowPort("in", PortDataType.DATASET)]))
        wf.add_edge(WorkflowEdge("a", "out", "b", "in"))
        path = tmp / "wf.json"
        service.save(wf, path)
        loaded = service.load(path)
        assert loaded.workflow_id == wf.workflow_id
        assert [n.node_id for n in loaded.nodes] == ["a", "b"]
        assert loaded.edges[0].source_port == "out"
        return "workflow roundtrip preserves id, nodes, edges"
    check("V03-09", "Workflow serialize/load roundtrip fidelity", v0309)

    # ---- V03-10: Workflow cycle rejected on save ------------------------
    def v0310() -> str:
        from tinyml.adapters.workflow.json_serializer import JsonWorkflowSerializer

        service = WorkflowService(JsonWorkflowSerializer(), EventBus())
        wf = service.create("Cyclic")
        wf.add_node(WorkflowNode("a", "x", input_ports=[WorkflowPort("in")], output_ports=[WorkflowPort("out")]))
        wf.add_node(WorkflowNode("b", "y", input_ports=[WorkflowPort("in")], output_ports=[WorkflowPort("out")]))
        wf.add_edge(WorkflowEdge("a", "out", "b", "in"))
        wf.add_edge(WorkflowEdge("b", "out", "a", "in"))
        try:
            service.save(wf, tmp / "cyclic.json")
        except WorkflowError as exc:
            assert "CYCLE_DETECTED" in str(exc)
            return "cyclic workflow rejected on save"
        raise AssertionError("cyclic workflow was saved")
    check("V03-10", "Cyclic workflow rejected at save time", v0310)

    # ---- V03-11: Hardware profile load + registry -----------------------
    def v0311() -> str:
        profiles_dir = Path(__file__).resolve().parents[1] / "profiles"
        service = HardwareService(
            __import__(
                "tinyml.domain.hardware.registry", fromlist=["HardwareProfileRegistry"]
            ).HardwareProfileRegistry(),
            __import__(
                "tinyml.adapters.hardware.profile_loader", fromlist=["HardwareProfileLoader"]
            ).HardwareProfileLoader(),
            EventBus(),
        )
        loaded = service.load_directory(profiles_dir / "mcu")
        assert len(loaded) >= 2
        for p in loaded:
            assert p.verification_status.value == "NOT_VERIFIED"
            assert p.ram_bytes is None  # unverified values must stay null
        return f"loaded={len(loaded)} profiles, all NOT_VERIFIED with null specs"
    check("V03-11", "Hardware profiles load; unverified values stay null", v0311)

    # ---- V03-12: Duplicate hardware target rejected ---------------------
    def v0312() -> str:
        from tinyml.domain.hardware.profile import HardwareCategory, HardwareProfile
        from tinyml.domain.hardware.registry import HardwareProfileRegistry

        registry = HardwareProfileRegistry()
        profile = HardwareProfile(
            target_id="dup",
            manufacturer="M",
            board_name="B",
            chip_name="C",
            category=HardwareCategory.MCU,
            architecture="ARM",
        )
        registry.register(profile)
        try:
            registry.register(profile)
        except HardwareProfileError as exc:
            assert exc.code == "DUPLICATE_PROFILE"
            return "duplicate target_id rejected"
        raise AssertionError("duplicate accepted")
    check("V03-12", "Duplicate hardware target_id rejected", v0312)

    # ---- V03-13: Deployment honestly reports NOT_IMPLEMENTED ------------
    def v0313() -> str:
        service = DeploymentService(
            __import__(
                "tinyml.domain.deployment.registry", fromlist=["DeploymentAdapterRegistry"]
            ).DeploymentAdapterRegistry(),
            EventBus(),
        )
        for mode in (DeploymentMode.MODEL_EXPORT, DeploymentMode.NATIVE_SOURCE):
            request = DeploymentRequest(model_id="m", target_id="t", mode=mode)
            assert service.check_compatibility(request) == CompatibilityStatus.NOT_IMPLEMENTED
            outcome = service.request_deployment(request)
            assert outcome.ok is False
            assert outcome.status == "NOT_IMPLEMENTED"
        return "both deployment modes honestly report NOT_IMPLEMENTED"
    check("V03-13", "Deployment reports NOT_IMPLEMENTED for both modes", v0313)

    # ---- V03-14: GUI launches and closes cleanly ------------------------
    def v0314() -> str:
        from PyQt6.QtCore import QTimer

        from tinyml.gui.main_window.main_window import MainWindow

        result = bootstrap(tmp / "gui_appdata")
        window = MainWindow(result.context)
        window.show()
        QTimer.singleShot(300, app.quit)
        code = app.exec()
        window.close()
        shutdown(result.context)
        assert code == 0
        return f"GUI event loop exited with code {code}"
    check("V03-14", "GUI launches, runs event loop, exits cleanly", v0314)

    # ---- V03-15: Log forwarding to event bus ----------------------------
    def v0315() -> str:
        result = bootstrap(tmp / "log_appdata")
        try:
            logging.getLogger("tinyml.validation").info("validation log probe")
            log_events = [
                e for e in result.context.event_bus.history if e.event_type == EventType.LOG_MESSAGE
            ]
            assert any("validation log probe" in e.payload["message"] for e in log_events)
            return "log record forwarded to event bus as log.message"
        finally:
            shutdown(result.context)
    check("V03-15", "Log records forwarded to GUI event bus", v0315)

    # ---- Report ---------------------------------------------------------
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    print(f"\n{'=' * 70}")
    print(f"INDEPENDENT FUNCTIONAL VERIFICATION: {passed} PASS / {failed} FAIL")
    print(f"{'=' * 70}")
    for r in results:
        print(f"[{r['status']:4}] {r['id']}  {r['desc']}")
        print(f"       -> {r['detail']}")
    out = Path(__file__).resolve().parents[1] / "docs" / "validation" / "phase_01" / "evidence"
    out.mkdir(parents=True, exist_ok=True)
    (out / "independent_functional_verification.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
