"""Home page: application status and quick actions."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from tinyml import __version__


class HomePage(QWidget):
    """Landing page with version info and quick actions."""

    new_project_requested = pyqtSignal()
    open_project_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        title = QLabel(f"TinyML Studio {__version__}", self)
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)

        subtitle = QLabel(
            "Cross-Platform AI Engineering & Embedded Deployment Platform\n"
            "Phase 01 - Core Application Architecture",
            self,
        )
        layout.addWidget(subtitle)

        self.new_project_button = QPushButton("New Project...", self)
        self.new_project_button.clicked.connect(self.new_project_requested)
        layout.addWidget(self.new_project_button)

        self.open_project_button = QPushButton("Open Project...", self)
        self.open_project_button.clicked.connect(self.open_project_requested)
        layout.addWidget(self.open_project_button)

        layout.addStretch(1)
