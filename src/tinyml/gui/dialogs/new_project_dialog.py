"""Dialog for creating a new project."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class NewProjectDialog(QDialog):
    """Collects project name, location and description."""

    def __init__(self, default_location: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New Project")
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit(self)
        self.name_edit.setObjectName("projectNameEdit")
        form.addRow("Project name:", self.name_edit)

        location_row = QHBoxLayout()
        self.location_edit = QLineEdit(str(default_location), self)
        self.location_edit.setObjectName("projectLocationEdit")
        browse = QPushButton("Browse...", self)
        browse.clicked.connect(self._browse)
        location_row.addWidget(self.location_edit)
        location_row.addWidget(browse)
        form.addRow("Location:", location_row)

        self.description_edit = QLineEdit(self)
        self.description_edit.setObjectName("projectDescriptionEdit")
        form.addRow("Description:", self.description_edit)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Select Project Location")
        if directory:
            self.location_edit.setText(directory)

    # -- results ----------------------------------------------------------

    def project_name(self) -> str:
        return self.name_edit.text().strip()

    def project_location(self) -> Path:
        return Path(self.location_edit.text().strip())

    def description(self) -> str:
        return self.description_edit.text().strip()
