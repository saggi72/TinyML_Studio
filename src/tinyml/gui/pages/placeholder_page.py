"""Placeholder page for features scheduled for later phases."""

from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget


class PlaceholderPage(QWidget):
    """Explicitly reports that a feature is not implemented yet."""

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        heading = QLabel(title, self)
        heading.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(heading)
        status = QLabel("NOT_IMPLEMENTED - scheduled for a later phase.", self)
        status.setObjectName("placeholderStatus")
        layout.addWidget(status)
        layout.addStretch(1)
