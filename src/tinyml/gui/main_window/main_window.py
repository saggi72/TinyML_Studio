"""Main application window.

The window is a thin presentation layer: it wires widgets to application services and
receives all background notifications through :class:`EventBridge` (GUI thread).
"""

from __future__ import annotations

import time
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QWidget,
)

from tinyml.application.project.project_manager import ProjectManager
from tinyml.core.application_context import ApplicationContext
from tinyml.core.events.event import Event
from tinyml.core.events.event_types import EventType
from tinyml.core.exceptions import ProjectError
from tinyml.core.tasks.task_manager import TaskManager
from tinyml.gui.dialogs.new_project_dialog import NewProjectDialog
from tinyml.gui.main_window.event_bridge import EventBridge
from tinyml.gui.navigation.navigation_panel import PAGES, NavigationPanel
from tinyml.gui.pages.home_page import HomePage
from tinyml.gui.pages.placeholder_page import PlaceholderPage
from tinyml.gui.pages.projects_page import ProjectsPage
from tinyml.gui.widgets.log_panel import LogPanel


class MainWindow(QMainWindow):
    """TinyML Studio main window."""

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._context = context
        self._project_manager: ProjectManager = context.services.resolve(ProjectManager)
        self._task_manager: TaskManager = context.services.resolve(TaskManager)

        self.setWindowTitle("TinyML Studio")
        self.resize(context.config.ui.window_width, context.config.ui.window_height)

        self._build_workspace()
        self._build_navigation()
        self._build_menu_and_toolbar()
        self._build_status_bar()
        self._build_log_dock()
        self._build_event_bridge()

        self._pages["projects"].refresh()
        self._navigation.select_page("home")

    # -- construction -----------------------------------------------------

    def _build_workspace(self) -> None:
        self._stack = QStackedWidget(self)
        self.setCentralWidget(self._stack)

        self._pages: dict[str, QWidget] = {}
        self._page_indices: dict[str, int] = {}

        home = HomePage(self)
        home.new_project_requested.connect(self._on_new_project)
        home.open_project_requested.connect(self._on_open_project)
        self._add_page("home", home)

        projects = ProjectsPage(self._project_manager, self)
        projects.new_button.clicked.connect(self._on_new_project)
        projects.open_button.clicked.connect(self._on_open_project)
        self._add_page("projects", projects)

        labels = {key: label for key, label, _ in PAGES}
        for key, _label, implemented in PAGES:
            if not implemented:
                self._add_page(key, PlaceholderPage(labels[key], self))

    def _add_page(self, key: str, widget: QWidget) -> None:
        self._page_indices[key] = self._stack.addWidget(widget)
        self._pages[key] = widget

    def _build_navigation(self) -> None:
        self._navigation = NavigationPanel(self)
        dock = QDockWidget("Navigation", self)
        dock.setObjectName("navigationDock")
        dock.setWidget(self._navigation)
        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
        self._navigation.page_selected.connect(self._on_page_selected)

    def _build_menu_and_toolbar(self) -> None:
        self._actions: dict[str, QAction] = {}
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("&File")
        self._add_action(file_menu, "New Project...", self._on_new_project, "Ctrl+N")
        self._add_action(file_menu, "Open Project...", self._on_open_project, "Ctrl+O")
        self._add_action(file_menu, "Save Project", self._on_save_project, "Ctrl+S")
        self._add_action(file_menu, "Close Project", self._on_close_project)
        file_menu.addSeparator()
        self._add_action(file_menu, "Exit", self.close, "Ctrl+Q")

        tools_menu = menu_bar.addMenu("&Tools")
        self._add_action(tools_menu, "Run Demo Background Task", self._on_run_demo_task)

        help_menu = menu_bar.addMenu("&Help")
        self._add_action(help_menu, "About", self._on_about)

        toolbar = self.addToolBar("Main")
        toolbar.setObjectName("mainToolbar")
        toolbar.addAction(self._actions["New Project..."])
        toolbar.addAction(self._actions["Open Project..."])
        toolbar.addAction(self._actions["Save Project"])
        toolbar.addSeparator()
        toolbar.addAction(self._actions["Run Demo Background Task"])

    def _add_action(self, menu, text: str, slot, shortcut: str | None = None) -> QAction:  # noqa: ANN001
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(shortcut)
        action.triggered.connect(slot)
        menu.addAction(action)
        self._actions[text] = action
        return action

    def _build_status_bar(self) -> None:
        self._status_label = QLabel("Ready", self)
        self.statusBar().addWidget(self._status_label, 1)
        self._task_label = QLabel("", self)
        self.statusBar().addPermanentWidget(self._task_label)

    def _build_log_dock(self) -> None:
        self._log_panel = LogPanel(self)
        dock = QDockWidget("Log", self)
        dock.setObjectName("logDock")
        dock.setWidget(self._log_panel)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)

    def _build_event_bridge(self) -> None:
        self._bridge = EventBridge(self._context.event_bus, self)
        self._bridge.event_received.connect(self._on_event)

    # -- event handling (GUI thread) --------------------------------------

    def _on_event(self, event: Event) -> None:
        if event.event_type == EventType.LOG_MESSAGE:
            self._log_panel.append_log(
                str(event.payload.get("level", "INFO")),
                str(event.payload.get("message", "")),
            )
        elif event.event_type == EventType.PROJECT_OPENED:
            self._pages["projects"].refresh()
            self._status_label.setText(f"Project opened: {event.payload.get('project_name')}")
        elif event.event_type == EventType.PROJECT_CREATED:
            self._pages["projects"].refresh()
            self._status_label.setText(f"Project created: {event.payload.get('project_name')}")
        elif event.event_type == EventType.PROJECT_CLOSED:
            self._pages["projects"].refresh()
            self._status_label.setText("Project closed")
        elif event.event_type == EventType.TASK_PROGRESS:
            self._task_label.setText(
                f"Task {event.payload.get('progress', 0.0):.0%} "
                f"{event.payload.get('message', '')}"
            )
        elif event.event_type == EventType.TASK_COMPLETED:
            self._task_label.setText("Task completed")
        elif event.event_type == EventType.TASK_FAILED:
            self._task_label.setText("Task failed")

    # -- navigation -------------------------------------------------------

    def _on_page_selected(self, key: str) -> None:
        index = self._page_indices.get(key)
        if index is not None:
            self._stack.setCurrentIndex(index)
            self._status_label.setText(f"Page: {key}")

    # -- project actions --------------------------------------------------

    def _on_new_project(self) -> None:
        dialog = NewProjectDialog(self._context.paths.projects_dir, self)
        if dialog.exec() != NewProjectDialog.DialogCode.Accepted:
            return
        name = dialog.project_name()
        if not name:
            QMessageBox.warning(self, "New Project", "Project name must not be empty.")
            return
        project_path = dialog.project_location() / name
        try:
            self._project_manager.create(project_path, name, description=dialog.description())
        except ProjectError as exc:
            QMessageBox.warning(self, "New Project", str(exc))
            return
        self._pages["projects"].refresh()
        self._navigation.select_page("projects")

    def _on_open_project(self) -> None:
        directory = QFileDialog.getExistingDirectory(
            self, "Open Project", str(self._context.paths.projects_dir)
        )
        if not directory:
            return
        try:
            self._project_manager.open(Path(directory))
        except ProjectError as exc:
            QMessageBox.warning(self, "Open Project", str(exc))
            return
        self._pages["projects"].refresh()
        self._navigation.select_page("projects")

    def _on_save_project(self) -> None:
        try:
            self._project_manager.save()
        except ProjectError as exc:
            QMessageBox.warning(self, "Save Project", str(exc))
            return
        self._pages["projects"].refresh()

    def _on_close_project(self) -> None:
        try:
            self._project_manager.close()
        except ProjectError as exc:
            QMessageBox.warning(self, "Close Project", str(exc))
            return
        self._pages["projects"].refresh()

    # -- demo task --------------------------------------------------------

    def _on_run_demo_task(self) -> None:
        """Submit a meaningful demo task proving the GUI stays responsive."""

        def demo_body(context) -> str:  # noqa: ANN001
            steps = 20
            for step in range(steps):
                context.check_cancelled()
                time.sleep(0.05)
                context.report_progress((step + 1) / steps, f"step {step + 1}/{steps}")
            return "demo task finished"

        self._task_manager.submit("demo", "Demo background task", demo_body)
        self._status_label.setText("Demo task submitted")

    # -- misc -------------------------------------------------------------

    def _on_about(self) -> None:
        QMessageBox.about(
            self,
            "About TinyML Studio",
            "TinyML Studio\nCross-Platform AI Engineering & Embedded Deployment Platform\n"
            "Phase 01 - Core Application Architecture",
        )

    def closeEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        self._bridge.close()
        super().closeEvent(event)
