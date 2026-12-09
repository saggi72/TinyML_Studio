"""Application entry point."""

from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from tinyml.core.bootstrap import bootstrap, shutdown
from tinyml.core.exceptions import TinyMLException
from tinyml.gui.main_window.main_window import MainWindow


def main(argv: list[str] | None = None) -> int:
    """Start the Qt application, run the bootstrap sequence and show the main window."""
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("TinyML Studio")
    app.setOrganizationName("TinyML Studio")

    try:
        result = bootstrap()
    except TinyMLException as exc:
        QMessageBox.critical(None, "TinyML Studio - Startup Error", str(exc))
        return 1

    window = MainWindow(result.context)
    window.show()
    exit_code = app.exec()
    shutdown(result.context)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
