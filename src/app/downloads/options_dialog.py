"""Diálogo para elegir carpeta y formato de cada descarga."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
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

from app.downloads.service import DOWNLOAD_FORMATS, safe_filename
from app.i18n import tr


class DownloadOptionsDialog(QDialog):

    def __init__(
        self,
        folder: str,
        parent: QWidget | None = None,
        filename: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Descargar canción"))
        self.setModal(True)
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        folder_row = QWidget()
        folder_layout = QHBoxLayout(folder_row)
        folder_layout.setContentsMargins(0, 0, 0, 0)
        folder_layout.setSpacing(6)
        self._folder_edit = QLineEdit(folder)
        self._folder_edit.setClearButtonEnabled(True)
        browse = QPushButton(tr("Examinar…"))
        browse.clicked.connect(self._on_browse)
        folder_layout.addWidget(self._folder_edit, stretch=1)
        folder_layout.addWidget(browse)
        form.addRow(tr("Guardar en:"), folder_row)

        self._name_edit = QLineEdit(safe_filename(filename))
        self._name_edit.setClearButtonEnabled(True)
        self._name_edit.setPlaceholderText(
            tr("Nombre del archivo (sin extensión); vacío = título original")
        )
        self._name_edit.setToolTip(
            tr("Puedes cambiar el nombre con el que se guardará la canción.")
        )
        form.addRow(tr("Nombre:"), self._name_edit)

        self._format_combo = QComboBox()
        for fmt, label in DOWNLOAD_FORMATS.items():
            self._format_combo.addItem(label, fmt)
        # M4A por defecto: es el que no necesita recodificar.
        index = self._format_combo.findData("m4a")
        if index >= 0:
            self._format_combo.setCurrentIndex(index)
        self._format_combo.setToolTip(
            tr("Elige el formato del archivo que se guardará en tu equipo.")
        )
        form.addRow(tr("Formato:"), self._format_combo)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def folder(self) -> str:
        return str(self._folder_edit.text() or "").strip()

    @property
    def fmt(self) -> str:
        return str(self._format_combo.currentData() or "m4a")

    @property
    def filename(self) -> str:
        """Nombre elegido (limpio); vacío = usar el título original."""
        return safe_filename(self._name_edit.text())

    def _on_browse(self) -> None:
        current = self.folder or str(Path.home() / "Música")
        folder = QFileDialog.getExistingDirectory(self, tr("Guardar en"), current)
        if folder:
            self._folder_edit.setText(folder)

    def accept(self) -> None:  # noqa: N802 - método de Qt
        if not self.folder:
            self._folder_edit.setFocus()
            return
        super().accept()
