"""Diálogo de actualización: muestra el changelog y descarga el release."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Any

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.i18n import tr
from app.updates.service import GITHUB_REPO_URL, choose_asset
from app.updates.workers import ReleaseDownloadWorker


def open_in_browser(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


def open_folder(folder: str) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))


def _run_new_version(path: str) -> bool:
    """Abre la nueva versión descargada. Devuelve True si se lanzó."""
    file_path = str(path)
    try:
        if sys.platform.startswith("win"):
            os.startfile(file_path)  # type: ignore[attr-defined]
            return True
        if sys.platform == "darwin":
            subprocess.Popen(["open", file_path], start_new_session=True)
            return True
        os.chmod(file_path, 0o755)
        subprocess.Popen([file_path], start_new_session=True)
        return True
    except OSError:
        return False


class UpdateDialog(QDialog):

    def __init__(self, release: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._release = dict(release)
        self._worker: ReleaseDownloadWorker | None = None

        version = str(self._release.get("tag_name") or "").lstrip("vV")
        self.setWindowTitle(tr("Nueva versión disponible: {version}").format(version=version))
        self.setModal(True)
        self.resize(640, 520)

        layout = QVBoxLayout(self)
        title = QLabel(tr("Hay una nueva versión de PyAmp: {version}").format(version=version))
        title_font = title.font()
        title_font.setBold(True)
        title_font.setPointSize(title_font.pointSize() + 2)
        title.setFont(title_font)
        layout.addWidget(title)

        body = QTextEdit()
        body.setReadOnly(True)
        body.setHtml(_release_html(self._release))
        layout.addWidget(body, stretch=1)

        self._progress = QProgressBar()
        self._progress.setVisible(False)
        layout.addWidget(self._progress)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self._download_button = QPushButton(tr("Descargar e instalar"))
        has_asset = choose_asset(self._release) is not None
        self._download_button.setEnabled(has_asset)
        self._download_button.clicked.connect(self._on_download)
        buttons.addWidget(self._download_button)
        open_button = QPushButton(tr("Abrir la página en el navegador"))
        open_button.clicked.connect(self._on_open_page)
        buttons.addWidget(open_button)
        buttons.addStretch(1)
        close_button = QPushButton(tr("Cerrar"))
        close_button.clicked.connect(self.reject)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

    def _on_open_page(self) -> None:
        url = str(self._release.get("html_url") or GITHUB_REPO_URL)
        open_in_browser(url)

    def _on_download(self) -> None:
        if self._worker is not None:
            return
        self._download_button.setEnabled(False)
        self._progress.setVisible(True)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        worker = ReleaseDownloadWorker(self._release, self)
        self._worker = worker
        worker.progress_changed.connect(self._progress.setValue)
        worker.download_finished.connect(self._on_downloaded)
        worker.failed.connect(self._on_download_failed)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_downloaded(self, path: str) -> None:
        self._worker = None
        self._progress.setVisible(False)
        self._download_button.setEnabled(True)
        answer = QMessageBox.question(
            self,
            tr("Descarga completada"),
            tr(
                "Se ha descargado:\n\n{path}\n\n" "¿Cerrar PyAmp y abrir la nueva versión ahora?"
            ).format(path=path),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer == QMessageBox.StandardButton.Yes and _run_new_version(path):
            app = QApplication.instance()
            if app is not None:
                app.quit()
            return
        # Si no se abre, al menos muestra dónde quedó el archivo.
        open_folder(str(os.path.dirname(path)))

    def _on_download_failed(self, message: str) -> None:
        self._worker = None
        self._progress.setVisible(False)
        self._download_button.setEnabled(True)
        QMessageBox.warning(
            self,
            tr("No se pudo descargar"),
            tr("La descarga falló: {error}").format(error=message),
        )


def _release_html(release: dict[str, Any]) -> str:
    version = str(release.get("tag_name") or "").lstrip("vV")
    name = str(release.get("name") or f"PyAmp {version}")
    body = str(release.get("body") or "").strip()
    url = str(release.get("html_url") or GITHUB_REPO_URL)
    if not body:
        body = tr("Esta versión no incluye notas de cambios.")
    # Escapa lo básico para que el Markdown no rompa el HTML.
    body = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    body_html = "<br>".join(body.splitlines())
    return (
        f"<b>{_escape(name)}</b><br>"
        f'<a href="{_escape(url)}">{_escape(url)}</a><br><br>'
        f"{body_html}"
    )


def _escape(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
