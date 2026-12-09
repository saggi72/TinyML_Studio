"""Projects page: list, create, open, close, save and rename projects."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tinyml.application.project.project_manager import ProjectManager
from tinyml.core.exceptions import ProjectError


class ProjectsPage(QWidget):
    """Minimal functional project management UI for Phase 01."""

    project_changed = pyqtSignal()

    def __init__(self, project_manager: ProjectManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project_manager = project_manager

        layout = QVBoxLayout(self)
        self._current_label = QLabel("No project open", self)
        self._current_label.setObjectName("currentProjectLabel")
        layout.addWidget(self._current_label)

        buttons = QHBoxLayout()
        self.new_button = QPushButton("New Project...", self)
        self.open_button = QPushButton("Open Project...", self)
        self.save_button = QPushButton("Save", self)
        self.close_button = QPushButton("Close", self)
        self.rename_button = QPushButton("Rename...", self)
        for button in (
            self.new_button,
            self.open_button,
            self.save_button,
            self.close_button,
            self.rename_button,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self._project_list = QListWidget(self)
        self._project_list.setObjectName("projectList")
        layout.addWidget(self._project_list, 1)

        self.save_button.clicked.connect(self._on_save)
        self.close_button.clicked.connect(self._on_close)
        self.rename_button.clicked.connect(self._on_rename)

    # -- public API -------------------------------------------------------

    def refresh(self) -> None:
        """Update the current-project label and button states."""
        project = self._project_manager.current_project
        if project is None:
            self._current_label.setText("No project open")
            self._project_list.clear()
        else:
            self._current_label.setText(
                f"Current project: {project.project_name}  ({project.project_path})"
            )
            self._project_list.clear()
            self._project_list.addItem(project.project_name)
        has_project = project is not None
        self.save_button.setEnabled(has_project)
        self.close_button.setEnabled(has_project)
        self.rename_button.setEnabled(has_project)

    # -- slots ------------------------------------------------------------

    def _on_save(self) -> None:
        try:
            self._project_manager.save()
        except ProjectError as exc:
            QMessageBox.warning(self, "Save Project", str(exc))
            return
        self.refresh()
        self.project_changed.emit()

    def _on_close(self) -> None:
        try:
            self._project_manager.close()
        except ProjectError as exc:
            QMessageBox.warning(self, "Close Project", str(exc))
            return
        self.refresh()
        self.project_changed.emit()

    def _on_rename(self) -> None:
        project = self._project_manager.current_project
        if project is None:
            return
        new_name, ok = QInputDialog.getText(
            self, "Rename Project", "New name:", text=project.project_name
        )
        if not ok or not new_name.strip():
            return
        try:
            self._project_manager.rename(new_name)
        except ProjectError as exc:
            QMessageBox.warning(self, "Rename Project", str(exc))
            return
        self.refresh()
        self.project_changed.emit()
