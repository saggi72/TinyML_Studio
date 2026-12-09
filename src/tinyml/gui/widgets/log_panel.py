"""Log panel widget: displays log messages forwarded by the event bridge."""

from __future__ import annotations

from PyQt6.QtWidgets import QPlainTextEdit, QWidget


class LogPanel(QPlainTextEdit):
    """Read-only log output."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("logPanel")
        self.setReadOnly(True)
        self.setMaximumBlockCount(2000)

    def append_log(self, level: str, message: str) -> None:
        self.appendPlainText(f"{level:<8} {message}")
