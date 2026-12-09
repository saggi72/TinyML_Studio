"""GUI tests: main window, navigation, project dialog and background tasks."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from tinyml.core.bootstrap import bootstrap, shutdown
from tinyml.core.tasks.task_manager import TaskManager
from tinyml.gui.main_window.main_window import MainWindow


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance() or QApplication([])
    return app


@pytest.fixture()
def window(qapp: QApplication, data_dir: Path):
    result = bootstrap(data_dir)
    main_window = MainWindow(result.context)
    yield main_window, result
    main_window.close()
    shutdown(result.context)


def test_main_window_opens(window) -> None:  # noqa: ANN001
    main_window, _ = window
    assert main_window.windowTitle() == "TinyML Studio"
    assert main_window.centralWidget() is not None


def test_navigation_switches_pages(window) -> None:  # noqa: ANN001
    main_window, _ = window

    main_window._navigation.select_page("projects")
    QApplication.processEvents()
    assert main_window._stack.currentWidget() is main_window._pages["projects"]

    main_window._navigation.select_page("home")
    QApplication.processEvents()
    assert main_window._stack.currentWidget() is main_window._pages["home"]


def test_placeholder_pages_report_not_implemented(window) -> None:  # noqa: ANN001
    from PyQt6.QtWidgets import QLabel

    main_window, _ = window

    placeholder = main_window._pages["training_center"]
    labels = [label.text() for label in placeholder.findChildren(QLabel)]
    assert any("NOT_IMPLEMENTED" in text for text in labels)


def test_project_dialog_fields(qapp: QApplication, tmp_path: Path) -> None:
    from tinyml.gui.dialogs.new_project_dialog import NewProjectDialog

    dialog = NewProjectDialog(tmp_path)
    dialog.name_edit.setText("Demo")
    dialog.description_edit.setText("desc")

    assert dialog.project_name() == "Demo"
    assert dialog.project_location() == tmp_path
    assert dialog.description() == "desc"


def test_background_task_does_not_block_ui(window) -> None:  # noqa: ANN001
    main_window, result = window
    task_manager: TaskManager = result.context.services.resolve(TaskManager)

    def body(ctx) -> str:  # noqa: ANN001
        for _ in range(50):
            ctx.check_cancelled()
            time.sleep(0.01)
        return "done"

    task = task_manager.submit("demo", "gui demo", body)

    # The GUI thread keeps processing events while the task runs.
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline and task.state.value != "COMPLETED":
        QApplication.processEvents()
        time.sleep(0.01)

    assert task.state.value == "COMPLETED"


def test_shutdown_closes_event_bridge(window) -> None:  # noqa: ANN001
    main_window, result = window

    main_window.close()

    assert result.context.event_bus.subscriber_count("*") == 0
