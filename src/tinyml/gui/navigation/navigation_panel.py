"""Navigation panel listing all workspace pages."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QListWidget, QListWidgetItem, QVBoxLayout, QWidget

#: (page key, display label, implemented in Phase 01)
PAGES: tuple[tuple[str, str, bool], ...] = (
    ("home", "Home", True),
    ("projects", "Projects", True),
    ("data_center", "Data Center", False),
    ("processing", "Processing", False),
    ("model_studio", "Model Studio", False),
    ("training_center", "Training Center", False),
    ("automl", "AutoML", False),
    ("evaluation", "Evaluation", False),
    ("optimization", "Optimization", False),
    ("workflow_designer", "Workflow Designer", False),
    ("deployment_studio", "Deployment Studio", False),
    ("hardware_manager", "Hardware Manager", False),
    ("experiment_manager", "Experiment Manager", False),
    ("plugin_manager", "Plugin Manager", False),
    ("settings", "Settings", False),
)


class NavigationPanel(QWidget):
    """Vertical list of workspace pages."""

    page_selected = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._list = QListWidget(self)
        self._list.setObjectName("navigationList")
        for key, label, implemented in PAGES:
            item = QListWidgetItem(label if implemented else f"{label}  (NOT_IMPLEMENTED)")
            item.setData(Qt.ItemDataRole.UserRole, key)
            self._list.addItem(item)
        self._list.currentItemChanged.connect(self._on_current_changed)
        layout.addWidget(self._list)

    def _on_current_changed(self, current: QListWidgetItem | None, _previous) -> None:  # noqa: ANN001
        if current is not None:
            self.page_selected.emit(current.data(Qt.ItemDataRole.UserRole))

    def select_page(self, key: str) -> None:
        """Programmatically select a page by key."""
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == key:
                self._list.setCurrentItem(item)
                return
