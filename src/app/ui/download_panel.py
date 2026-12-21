"""Vista Descargas: buscar en YouTube, escuchar y descargar."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.downloads.service import is_url
from app.downloads.workers import PreviewWorker, SearchWorker
from app.i18n import tr
from app.utils.time_format import format_duration

#: Columnas de la tabla de resultados.
COLUMN_TITLE, COLUMN_ARTIST, COLUMN_DURATION = range(3)

#: Lado del recuadro con la imagen de la canción elegida.
PREVIEW_SIZE_PX = 96


def _duration_ms(value: object) -> int:
    try:
        if isinstance(value, bool):
            return 0
        if isinstance(value, (int, float)):
            return max(0, int(value))
        if isinstance(value, str) and value.strip():
            return max(0, int(float(value)))
    except (TypeError, ValueError):
        return 0
    return 0


class DownloadPanel(QWidget):

    #: Pide reproducir una vista previa: (url directa, título, artista).
    preview_requested = Signal(str, str, str)
    #: Pide descargar la canción seleccionada (diccionario de resultados).
    download_requested = Signal(object)
    #: Texto informativo que la ventana muestra en su barra de estado inferior.
    status_message = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._results: list[dict[str, object]] = []
        self._search_worker: SearchWorker | None = None
        self._preview_worker: PreviewWorker | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        hint = QLabel(
            tr(
                "Pega un enlace de YouTube (o de otra web) para esa canción, "
                "o escribe un título para buscar. Después puedes escucharla "
                "antes de descargarla."
            )
        )
        hint.setWordWrap(True)
        root.addWidget(hint)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self._query_edit = QLineEdit()
        self._query_edit.setPlaceholderText(
            tr("https://youtube.com/watch?v=...  o  «nombre de la canción»")
        )
        self._query_edit.setClearButtonEnabled(True)
        self._query_edit.returnPressed.connect(self._on_search)
        search_row.addWidget(self._query_edit, stretch=1)
        self._search_button = QPushButton(tr("Buscar"))
        self._search_button.clicked.connect(self._on_search)
        search_row.addWidget(self._search_button)
        root.addLayout(search_row)

        self._table = QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels((tr("Nombre"), tr("Artista"), tr("Duración")))
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(COLUMN_TITLE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COLUMN_ARTIST, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COLUMN_DURATION, QHeaderView.ResizeMode.ResizeToContents)
        self._table.itemSelectionChanged.connect(self._update_buttons)
        self._table.itemSelectionChanged.connect(self._on_result_selected)
        self._table.itemDoubleClicked.connect(lambda _item: self._on_preview())
        root.addWidget(self._table, stretch=1)

        # Imagen de la canción elegida (miniatura del resultado).
        media_row = QHBoxLayout()
        media_row.setSpacing(8)
        self._preview_label = QLabel()
        self._preview_label.setFixedSize(PREVIEW_SIZE_PX, PREVIEW_SIZE_PX)
        self._preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_label.setFrameShape(QFrame.Shape.StyledPanel)
        self._preview_label.setVisible(False)
        self._preview_url = ""
        self._pending_reply: QNetworkReply | None = None
        self._nam = QNetworkAccessManager(self)
        media_row.addWidget(self._preview_label)
        root.addLayout(media_row)

        # El estado ya no se dibuja encima de los botones: se envía a la
        # barra de estado de la ventana principal. Se conserva el QLabel
        # oculto para no romper la API de `status_label`.
        self._status = QLabel(tr("Escribe algo para buscar."))
        self._status.setVisible(False)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self._preview_button = QPushButton(tr("Escuchar"))
        self._preview_button.setToolTip(tr("Reproduce la canción elegida antes de descargarla"))
        self._preview_button.clicked.connect(self._on_preview)
        self._preview_button.setEnabled(False)
        actions.addWidget(self._preview_button)
        self._download_button = QPushButton(tr("Descargar"))
        self._download_button.setToolTip(tr("Guarda la canción en tu equipo"))
        self._download_button.clicked.connect(self._on_download)
        self._download_button.setEnabled(False)
        actions.addWidget(self._download_button)
        actions.addStretch(1)
        root.addLayout(actions)

    # ---------------------------------------------------------- API pública
    @property
    def status_label(self) -> QLabel:
        return self._status

    def focus_query(self) -> None:
        self._query_edit.setFocus()
        self._query_edit.selectAll()

    def set_status(self, text: str) -> None:
        self._status.setText(text)
        self.status_message.emit(text)

    def is_busy(self) -> bool:
        return self._search_worker is not None or self._preview_worker is not None

    def selected_result(self) -> dict[str, object] | None:
        row = self._table.currentRow()
        if 0 <= row < len(self._results):
            return self._results[row]
        return None

    # ------------------------------------------------------------- miniatura
    def _on_result_selected(self) -> None:
        """Muestra la imagen del resultado seleccionado (carga en segundo plano)."""
        item = self.selected_result()
        url = str(item.get("thumbnail") or "").strip() if item else ""
        if not url or url == self._preview_url:
            if not url:
                self._clear_preview()
            return
        self._preview_url = url
        self._preview_label.setText(tr("Cargando imagen…"))
        self._preview_label.setPixmap(QPixmap())
        self._preview_label.setVisible(True)
        request = QNetworkRequest(QUrl(url))
        reply = self._nam.get(request)
        self._pending_reply = reply
        reply.finished.connect(lambda r=reply, wanted=url: self._on_thumbnail_ready(r, wanted))

    def _on_thumbnail_ready(self, reply: QNetworkReply, wanted: str) -> None:
        reply.deleteLater()
        if self._pending_reply is reply:
            self._pending_reply = None
        if wanted != self._preview_url:
            return  # la selección cambió mientras cargaba
        data = bytes(reply.readAll())
        pixmap = QPixmap()
        if reply.error() != QNetworkReply.NetworkError.NoError or not pixmap.loadFromData(data):
            self._preview_label.setText(tr("Sin imagen"))
            self._preview_label.setPixmap(QPixmap())
            return
        self._preview_label.setText("")
        self._preview_label.setPixmap(
            pixmap.scaled(
                self._preview_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _clear_preview(self) -> None:
        self._preview_url = ""
        self._preview_label.setVisible(False)
        self._preview_label.setPixmap(QPixmap())
        self._preview_label.setText("")

    # ------------------------------------------------------------- internos
    def _on_search(self) -> None:
        query = self._query_edit.text().strip()
        if not query:
            self.set_status(tr("Escribe un enlace o un título para buscar."))
            return
        if self._search_worker is not None:
            return
        self._clear_preview()
        self._search_button.setEnabled(False)
        self._preview_button.setEnabled(False)
        self._download_button.setEnabled(False)
        kind = tr("enlace") if is_url(query) else tr("búsqueda")
        self.set_status(tr("Buscando {kind}…").format(kind=kind))
        worker = SearchWorker(query, self)
        worker.results_ready.connect(self._on_results)
        worker.failed.connect(self._on_search_failed)
        worker.finished.connect(worker.deleteLater)
        self._search_worker = worker
        worker.start()

    def _on_results(self, results: list) -> None:
        self._search_worker = None
        self._search_button.setEnabled(True)
        self._results = [dict(item) for item in results if isinstance(item, dict)]
        self._table.setRowCount(0)
        self._table.setRowCount(len(self._results))
        for row, item in enumerate(self._results):
            title = QTableWidgetItem(str(item.get("title") or ""))
            artist = QTableWidgetItem(str(item.get("artist") or tr("(sin artista)")))
            duration_ms = _duration_ms(item.get("duration_ms"))
            duration = QTableWidgetItem(format_duration(duration_ms) if duration_ms > 0 else "—")
            duration.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._table.setItem(row, COLUMN_TITLE, title)
            self._table.setItem(row, COLUMN_ARTIST, artist)
            self._table.setItem(row, COLUMN_DURATION, duration)
        if self._results:
            self._table.selectRow(0)
            self.set_status(
                tr("{count} resultado(s). Elige uno para escucharlo o descargarlo.").format(
                    count=len(self._results)
                )
            )
        else:
            self.set_status(tr("No se encontraron canciones para esa búsqueda."))
        self._update_buttons()

    def _on_search_failed(self, message: str) -> None:
        self._search_worker = None
        self._search_button.setEnabled(True)
        self.set_status(tr("No se pudo buscar: {error}").format(error=message))
        self._update_buttons()

    def _on_preview(self) -> None:
        item = self.selected_result()
        if item is None or self._preview_worker is not None:
            return
        url = str(item.get("url") or "")
        if not url:
            return
        self._preview_button.setEnabled(False)
        self.set_status(tr("Preparando la escucha…"))
        worker = PreviewWorker(
            url,
            str(item.get("title") or ""),
            str(item.get("artist") or ""),
            self,
        )
        worker.preview_ready.connect(self._on_preview_ready)
        worker.failed.connect(self._on_preview_failed)
        worker.finished.connect(worker.deleteLater)
        self._preview_worker = worker
        worker.start()

    def _on_preview_ready(self, url: str, title: str, artist: str) -> None:
        self._preview_worker = None
        self._preview_button.setEnabled(True)
        self.set_status(tr("Reproduciendo vista previa: {title}").format(title=title))
        self.preview_requested.emit(url, title, artist)

    def _on_preview_failed(self, message: str) -> None:
        self._preview_worker = None
        self._preview_button.setEnabled(True)
        self.set_status(tr("No se pudo reproducir: {error}").format(error=message))

    def _on_download(self) -> None:
        item = self.selected_result()
        if item is None:
            return
        self.download_requested.emit(dict(item))

    def _update_buttons(self) -> None:
        has_selection = self.selected_result() is not None
        busy = self.is_busy()
        self._preview_button.setEnabled(has_selection and not busy)
        self._download_button.setEnabled(has_selection)

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802 - método de Qt
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self._query_edit.hasFocus():
            self._on_search()
            event.accept()
            return
        super().keyPressEvent(event)
