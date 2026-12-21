from __future__ import annotations

import urllib.parse
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStyle,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.i18n import tr
from app.library.covers import extract_cover
from app.themes import Theme, tabs_stylesheet
from app.ui.history_share import (
    MEDAL_COLORS,
    REST_COLOR,
    HistoryShareDialog,
)
from app.ui.history_share import entry_artist as _entry_artist
from app.ui.history_share import entry_int as _entry_int
from app.ui.history_share import entry_title as _entry_title
from app.utils.time_format import format_duration

NOT_READY_TEXT = "Aún no está listo :/"

#: Lado del recuadro con la carátula en las filas de descargas.
COVER_SIZE_PX = 56

#: Cadencia de la cuenta atrás del ranking mensual.
COUNTDOWN_TICK_MS = 1000

#: Origen de una descarga (clave guardada en BD → texto traducible).
DOWNLOAD_SOURCE_LABELS: dict[str, str] = {
    "search": "Búsqueda de canciones",
    "downloads": "Panel de descargas",
}


def next_ready_moment(now: datetime | None = None) -> datetime:
    """Próximo día 1 a las 00:00, cuando se publica el ranking del mes."""
    now = now or datetime.now()
    year, month = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
    return datetime(year, month, 1)


def format_countdown(remaining_seconds: int) -> str:
    """Cuenta atrás en formato DD:HH:MM:SS."""
    total = max(0, int(remaining_seconds))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{days:02d}:{hours:02d}:{minutes:02d}:{seconds:02d}"


def _youtube_link(entry: dict[str, object]) -> str:
    link = str(entry.get("link") or "").strip()
    if link and "music.apple.com" not in link and "deezer.com" not in link:
        return link
    title = str(entry.get("title") or "").strip()
    artist = str(entry.get("artist") or "").strip()
    query = f"{artist} {title}".strip()
    if not query:
        return link
    params = urllib.parse.urlencode({"search_query": query})
    return f"https://www.youtube.com/results?{params}"


class CtrlClickLabel(QLabel):

    def mouseReleaseEvent(self, event: object) -> None:  # noqa: N802
        modifiers = getattr(event, "modifiers", lambda: Qt.KeyboardModifier.NoModifier)()
        button = getattr(event, "button", lambda: Qt.MouseButton.NoButton)()
        if button == Qt.MouseButton.LeftButton and modifiers & Qt.KeyboardModifier.ControlModifier:
            anchor = self.anchorAt(event.position().toPoint())  # type: ignore[attr-defined]
            if anchor:
                if not QDesktopServices.openUrl(QUrl(anchor)):
                    QApplication.clipboard().setText(anchor)
                    QMessageBox.information(
                        self,
                        tr("Enlace copiado"),
                        tr("No se pudo abrir el navegador. El enlace se copió al " "portapapeles."),
                    )
                event.accept()  # type: ignore[attr-defined]
                return
        super().mouseReleaseEvent(event)  # type: ignore[arg-type]


class HistoryWindow(QDialog):

    delete_requested = Signal(int)
    delete_download_requested = Signal(int)
    download_requested = Signal(object)
    clear_searches_requested = Signal()
    clear_downloads_requested = Signal()
    clear_history_requested = Signal()

    def __init__(
        self,
        entries: list[dict[str, object]] | None = None,
        *,
        ready: bool = False,
        searches: list[dict[str, object]] | None = None,
        downloads: list[dict[str, object]] | None = None,
        parent: QWidget | None = None,
        theme: Theme | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Historial — PyAmp"))
        self.setModal(True)
        self.resize(620, 560)
        self._entries: list[dict[str, object]] = [dict(entry) for entry in (entries or [])]
        self._ready = bool(ready)
        self._searches: list[dict[str, object]] = []
        self._downloads: list[dict[str, object]] = []
        self._countdown_label: QLabel | None = None
        self._ready_at = next_ready_moment()
        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(COUNTDOWN_TICK_MS)
        self._countdown_timer.timeout.connect(self._update_countdown)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        self._tabs = QTabWidget()
        if theme is not None:
            self._tabs.setStyleSheet(tabs_stylesheet(theme))
        self._tabs.addTab(self._build_ranking(entries, ready), tr("Más escuchadas"))
        self._index_searches = self._tabs.addTab(self._build_searches(searches), tr("Búsquedas"))
        self._index_downloads = self._tabs.addTab(self._build_downloads(downloads), tr("Descargas"))
        layout.addWidget(self._tabs, stretch=1)

        # La misma zona de abajo para todas las pestañas: cada una muestra
        # solo sus propios botones (ver _sync_bottom_buttons).
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        close = QPushButton(tr("Cerrar"))
        close.clicked.connect(self.accept)

        self._button_clear_history = QPushButton(tr("Borrar"))
        self._button_clear_history.setToolTip(tr("Borra el ranking de más escuchadas"))
        self._button_clear_history.clicked.connect(self._on_clear_history)

        self._button_share = QPushButton(tr("Compartir"))
        self._button_share.setToolTip(tr("Comparte una imagen del ranking con el tema de la app"))
        self._button_share.clicked.connect(self._on_share)

        self._button_export = QPushButton(tr("Descargar"))
        self._button_export.setToolTip(tr("Guarda el ranking en PNG, MD o TXT"))
        self._button_export.clicked.connect(self._on_export)

        self._button_clear_searches = QPushButton(tr("Eliminar todas las búsquedas"))
        self._button_clear_searches.setToolTip(tr("Borra todo el historial de búsquedas"))
        self._button_clear_searches.clicked.connect(self._on_clear_searches)

        self._button_clear_downloads = QPushButton(tr("Eliminar todas las descargas"))
        self._button_clear_downloads.setToolTip(tr("Borra todo el historial de descargas"))
        self._button_clear_downloads.clicked.connect(self._on_clear_downloads)

        bottom.addStretch(1)
        bottom.addWidget(close)
        for button in (
            self._button_clear_history,
            self._button_share,
            self._button_export,
            self._button_clear_searches,
            self._button_clear_downloads,
        ):
            bottom.addWidget(button)
        layout.addLayout(bottom)

        self._tabs.currentChanged.connect(self._sync_bottom_buttons)
        self._sync_bottom_buttons(self._tabs.currentIndex())

    def show_tab(self, tab: str) -> None:
        """Abre directamente Ranking, Búsquedas o Descargas."""
        indexes = {
            "ranking": 0,
            "searches": self._index_searches,
            "downloads": self._index_downloads,
        }
        index = indexes.get(tab, 0)
        if 0 <= index < self._tabs.count():
            self._tabs.setCurrentIndex(index)

    def _sync_bottom_buttons(self, index: int) -> None:
        """Muestra en la zona de abajo los botones de la pestaña activa."""
        on_ranking = index == 0
        self._button_clear_history.setVisible(on_ranking)
        self._button_share.setVisible(on_ranking)
        self._button_export.setVisible(on_ranking)
        has_ranks = bool(self._entries)
        self._button_clear_history.setEnabled(has_ranks)
        self._button_share.setEnabled(has_ranks)
        self._button_export.setEnabled(has_ranks)
        self._button_clear_searches.setVisible(index == self._index_searches)
        self._button_clear_downloads.setVisible(index == self._index_downloads)

    def _on_clear_history(self) -> None:
        if not self._entries:
            return
        answer = QMessageBox.question(
            self,
            tr("Borrar"),
            tr("¿Seguro que quieres borrar el historial de más escuchadas?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._entries = []
        self.clear_history_requested.emit()
        # Reconstruir fuera de la señal del botón (ver _delete_search).
        QTimer.singleShot(0, self._rebuild_ranking)

    def _on_clear_downloads(self) -> None:
        if not self._downloads:
            return
        answer = QMessageBox.question(
            self,
            tr("Eliminar todas las descargas"),
            tr("¿Seguro que quieres eliminar todas las descargas guardadas?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._downloads = []
        self.clear_downloads_requested.emit()
        QTimer.singleShot(0, self._rebuild_downloads)

    def _on_share(self) -> None:
        HistoryShareDialog(self._entries, allow_text=False, parent=self).exec()

    def _on_export(self) -> None:
        HistoryShareDialog(self._entries, allow_text=True, parent=self).exec()

    def _on_clear_searches(self) -> None:
        if not self._searches:
            return
        answer = QMessageBox.question(
            self,
            tr("Eliminar todas las búsquedas"),
            tr("¿Seguro que quieres eliminar todas las búsquedas guardadas?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._searches = []
        self.clear_searches_requested.emit()
        QTimer.singleShot(0, self._rebuild_searches)

    def _build_ranking(self, entries: list[dict[str, object]] | None, ready: bool) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        title = QLabel(tr("Las 10 canciones más escuchadas"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self._entries = [dict(entry) for entry in (entries or [])]
        self._ready = bool(ready)

        # Contenido intercambiable: filas del ranking o placeholder con
        # cuenta atrás (se vuelve a montar tras «Borrar»).
        body = QWidget()
        self._ranking_layout = QVBoxLayout(body)
        self._ranking_layout.setContentsMargins(0, 0, 0, 0)
        self._ranking_layout.setSpacing(8)
        layout.addWidget(body, stretch=1)
        self._rebuild_ranking()
        return page

    def _rebuild_ranking(self) -> None:
        self._countdown_timer.stop()
        self._countdown_label = None
        while self._ranking_layout.count():
            item = self._ranking_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

        rows = self._entries[:10] if self._ready else []
        if not rows:
            placeholder = QLabel(
                tr("Todavía no hay canciones escuchadas.") if self._ready else tr(NOT_READY_TEXT)
            )
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            placeholder.setWordWrap(True)
            self._ranking_layout.addStretch(1)
            self._ranking_layout.addWidget(placeholder)
            if not self._ready:
                # Cuenta atrás hasta que el ranking del mes esté disponible.
                self._countdown_label = QLabel("")
                self._countdown_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self._countdown_label.setWordWrap(True)
                self._ranking_layout.addWidget(self._countdown_label)
                self._update_countdown()
                self._countdown_timer.start()
            self._ranking_layout.addStretch(1)
        else:
            for index, entry in enumerate(rows):
                self._ranking_layout.addWidget(self._build_row(index, entry))
            self._ranking_layout.addStretch(1)

    def _update_countdown(self) -> None:
        if self._countdown_label is None:
            return
        remaining = int((self._ready_at - datetime.now()).total_seconds())
        if remaining <= 0:
            self._countdown_label.setText(tr("Ya está listo :D"))
            self._countdown_timer.stop()
            return
        self._countdown_label.setText(
            tr("Estará listo en {countdown}").format(countdown=format_countdown(remaining))
        )

    def _build_searches(self, searches: list[dict[str, object]] | None) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        title = QLabel(tr("Canciones buscadas:"))
        layout.addWidget(title)

        self._search_scroll = QScrollArea()
        self._search_scroll.setWidgetResizable(True)
        self._search_scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        self._search_layout = QVBoxLayout(content)
        self._search_layout.setContentsMargins(0, 0, 0, 0)
        self._search_layout.setSpacing(6)
        self._search_scroll.setWidget(content)
        layout.addWidget(self._search_scroll, stretch=1)

        self._searches = [dict(entry) for entry in (searches or [])]
        self._rebuild_searches()
        return page

    def _rebuild_searches(self) -> None:
        while self._search_layout.count():
            item = self._search_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not self._searches:
            placeholder = QLabel(tr("Todavía no hay canciones buscadas."))
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            placeholder.setWordWrap(True)
            self._search_layout.addStretch(1)
            self._search_layout.addWidget(placeholder)
            self._search_layout.addStretch(1)
            return
        for entry in self._searches:
            self._search_layout.addWidget(self._build_search_row(entry))
        self._search_layout.addStretch(1)

    def _build_search_row(self, entry: dict[str, object]) -> QFrame:
        frame = QFrame()
        frame.setProperty("historyCard", True)
        row = QHBoxLayout(frame)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(10)

        info = QVBoxLayout()
        info.setSpacing(2)
        title = str(entry.get("title") or tr("Sin título"))
        artist = str(entry.get("artist") or tr("Artista desconocido"))
        duration_ms = _entry_int(entry, "duration_ms")
        link = _youtube_link(entry)

        name_label = QLabel(title)
        name_font = name_label.font()
        name_font.setBold(True)
        name_label.setFont(name_font)
        name_label.setWordWrap(True)
        info.addWidget(name_label)
        info.addWidget(QLabel(tr("Artista: {artist}").format(artist=artist)))
        info.addWidget(
            QLabel(
                tr("Duración: {duration}").format(
                    duration=format_duration(duration_ms) if duration_ms > 0 else "—"
                )
            )
        )
        link_label = CtrlClickLabel()
        if link:
            link_label.setText(tr("Enlace: {link}").format(link=f'<a href="{link}">{link}</a>'))
            link_label.setOpenExternalLinks(False)
            link_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            link_label.setToolTip(tr("Ctrl+clic para abrir en el navegador"))
        else:
            link_label.setText(tr("Enlace: —"))
        link_label.setWordWrap(True)
        info.addWidget(link_label)
        row.addLayout(info, stretch=1)

        actions = QHBoxLayout()
        actions.setSpacing(4)
        actions.addStretch(1)
        delete_button = QToolButton()
        delete_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
        delete_button.setToolTip(tr("Eliminar esta búsqueda"))
        delete_button.setAccessibleName(tr("Eliminar esta búsqueda"))
        delete_button.clicked.connect(
            lambda _checked=False, search_id=_entry_int(entry, "id"): self._delete_search(search_id)
        )
        download_button = QToolButton()
        download_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_ArrowDown))
        download_button.setToolTip(tr("Descargar esta canción"))
        download_button.setAccessibleName(tr("Descargar esta canción"))
        download_button.clicked.connect(
            lambda _checked=False, data=dict(entry): self.download_requested.emit(data)
        )
        actions.addWidget(delete_button)
        actions.addWidget(download_button)
        row.addLayout(actions)
        return frame

    def _delete_search(self, search_id: int) -> None:
        if search_id <= 0:
            return
        self._searches = [entry for entry in self._searches if _entry_int(entry, "id") != search_id]
        self.delete_requested.emit(search_id)
        # Reconstruir fuera de la señal del botón: borrar el propio botón
        # dentro de su clicked puede terminar en un fallo de Qt.
        QTimer.singleShot(0, self._rebuild_searches)

    # ------------------------------------------------------------- descargas
    def _build_downloads(self, downloads: list[dict[str, object]] | None) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        title = QLabel(tr("Descargas realizadas:"))
        layout.addWidget(title)

        self._downloads_scroll = QScrollArea()
        self._downloads_scroll.setWidgetResizable(True)
        self._downloads_scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        self._downloads_layout = QVBoxLayout(content)
        self._downloads_layout.setContentsMargins(0, 0, 0, 0)
        self._downloads_layout.setSpacing(6)
        self._downloads_scroll.setWidget(content)
        layout.addWidget(self._downloads_scroll, stretch=1)

        self._downloads = [dict(entry) for entry in (downloads or [])]
        self._rebuild_downloads()
        return page

    def _rebuild_downloads(self) -> None:
        while self._downloads_layout.count():
            item = self._downloads_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not self._downloads:
            placeholder = QLabel(tr("Todavía no hay descargas."))
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            placeholder.setWordWrap(True)
            self._downloads_layout.addStretch(1)
            self._downloads_layout.addWidget(placeholder)
            self._downloads_layout.addStretch(1)
            return
        for entry in self._downloads:
            self._downloads_layout.addWidget(self._build_download_row(entry))
        self._downloads_layout.addStretch(1)

    def _build_download_row(self, entry: dict[str, object]) -> QFrame:
        frame = QFrame()
        frame.setProperty("historyCard", True)
        row = QHBoxLayout(frame)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(10)

        # Imagen de la canción: la carátula guardada en el propio archivo.
        row.addWidget(self._build_cover(str(entry.get("path") or "")))

        info = QVBoxLayout()
        info.setSpacing(2)
        title = str(entry.get("title") or tr("Sin título"))
        artist = str(entry.get("artist") or "").strip() or tr("Artista desconocido")
        source = str(entry.get("source") or "").strip()
        when = str(entry.get("downloaded_at") or "").strip()

        name_label = QLabel(title)
        name_font = name_label.font()
        name_font.setBold(True)
        name_label.setFont(name_font)
        name_label.setWordWrap(True)
        info.addWidget(name_label)
        info.addWidget(QLabel(tr("Artista: {artist}").format(artist=artist)))
        details = [tr("Fecha: {date}").format(date=when or "—")]
        if source:
            label = tr(DOWNLOAD_SOURCE_LABELS.get(source, source))
            details.insert(0, tr("Origen: {source}").format(source=label))
        info.addWidget(QLabel(" · ".join(details)))
        path_label = QLabel(str(entry.get("path") or ""))
        path_label.setWordWrap(True)
        path_label.setProperty("muted", True)
        info.addWidget(path_label)
        row.addLayout(info, stretch=1)

        delete_button = QToolButton()
        delete_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
        delete_button.setToolTip(tr("Eliminar esta descarga del historial"))
        delete_button.setAccessibleName(tr("Eliminar esta descarga del historial"))
        delete_button.clicked.connect(
            lambda _checked=False, download_id=_entry_int(entry, "id"): self._delete_download(
                download_id
            )
        )
        row.addWidget(delete_button)
        return frame

    def _build_cover(self, path: str) -> QLabel:
        """Recuadro con la carátula del archivo descargado (o una nota ♪)."""
        label = QLabel()
        label.setFixedSize(COVER_SIZE_PX, COVER_SIZE_PX)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setFrameShape(QFrame.Shape.StyledPanel)
        pixmap = self._cover_pixmap(path)
        if pixmap is None:
            label.setText("♪")
            label.setProperty("muted", True)
            return label
        label.setPixmap(
            pixmap.scaled(
                label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        return label

    @staticmethod
    def _cover_pixmap(path: str) -> QPixmap | None:
        if not path:
            return None
        try:
            cover_path = extract_cover(path)
        except Exception:  # noqa: BLE001 - archivo inexistente o ilegible
            return None
        if not cover_path:
            return None
        pixmap = QPixmap(cover_path)
        return pixmap if not pixmap.isNull() else None

    def _delete_download(self, download_id: int) -> None:
        if download_id <= 0:
            return
        self._downloads = [
            entry for entry in self._downloads if _entry_int(entry, "id") != download_id
        ]
        self.delete_download_requested.emit(download_id)
        # Fuera de la señal del botón (ver _delete_search).
        QTimer.singleShot(0, self._rebuild_downloads)

    def _build_row(self, index: int, entry: dict[str, object]) -> QFrame:
        color = MEDAL_COLORS[index] if index < len(MEDAL_COLORS) else REST_COLOR
        text_color = "#101014" if index < len(MEDAL_COLORS) else "#ffffff"
        frame = QFrame()
        frame.setObjectName("historyRow")
        frame.setStyleSheet(
            f"QFrame#historyRow {{ background-color: {color};"
            f" border-radius: 6px; padding: 6px; }}"
        )
        row = QVBoxLayout(frame)
        row.setContentsMargins(8, 4, 8, 4)
        raw_count = entry.get("count")
        count = raw_count if isinstance(raw_count, int) else 0
        label = QLabel(
            tr("{rank}. {title} — {artist}  ({count}×)").format(
                rank=index + 1,
                title=_entry_title(entry),
                artist=_entry_artist(entry),
                count=count,
            )
        )
        label.setStyleSheet(f"color: {text_color};")
        label.setWordWrap(True)
        row.addWidget(label)
        return frame

    # ------------------------------------------------------------------ cierre
    def done(self, result: int) -> None:
        self._countdown_timer.stop()
        super().done(result)

    def closeEvent(self, event: object) -> None:
        self._countdown_timer.stop()
        super().closeEvent(event)  # type: ignore[arg-type]
