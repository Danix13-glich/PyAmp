from __future__ import annotations

import bisect
import logging
import re
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.i18n import tr
from app.library.models import Track
from app.lyrics.online import OnlineLyrics
from app.utils.paths import LYRICS_DIR

logger = logging.getLogger(__name__)

#: Marcas de tiempo LRC: ``[mm:ss]``, ``[mm:ss.xx]`` o ``[mm:ss.xxx]``.
LRC_TIME_RE = re.compile(r"\[(\d{1,2}):(\d{1,2})(?:[.:](\d{1,3}))?\]")

WINDOW_TITLE_MIN = (260, 320)

#: Aviso centrado cuando la pista no tiene letra disponible.
PLACEHOLDER_TEXT = "Letra no disponible :("


def parse_lrc(text: str) -> list[tuple[int, str]]:
    entries: list[tuple[int, str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        times = LRC_TIME_RE.findall(line)
        if not times:
            continue  # metatag o texto sin sincronizar
        lyric = LRC_TIME_RE.sub("", line).strip()
        if not lyric:
            continue
        for minutes, seconds, fraction in times:
            frac_ms = int(fraction.ljust(3, "0")[:3]) if fraction else 0
            position_ms = int(minutes) * 60000 + int(seconds) * 1000 + frac_ms
            entries.append((position_ms, lyric))
    entries.sort(key=lambda entry: entry[0])
    return entries


def find_lrc_path(track_path: str) -> Path | None:
    audio = Path(track_path)
    candidates = (audio.with_suffix(".lrc"), LYRICS_DIR / f"{audio.stem}.lrc")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


class _ManualLyricsDialog(QDialog):

    def __init__(self, title: str, artist: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Buscar letra manualmente"))
        self.setModal(True)
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self._edit_title = QLineEdit(title)
        self._edit_title.setPlaceholderText(tr("Nombre de la canción"))
        self._edit_artist = QLineEdit(artist)
        self._edit_artist.setPlaceholderText(tr("Artista"))
        form.addRow(tr("Nombre:"), self._edit_title)
        form.addRow(tr("Artista:"), self._edit_artist)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_ok)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def title_text(self) -> str:
        return self._edit_title.text().strip()

    @property
    def artist_text(self) -> str:
        return self._edit_artist.text().strip()

    def _on_ok(self) -> None:
        if not self.title_text:
            self._edit_title.setFocus()
            return
        self.accept()


class LyricsWindow(QDialog):

    seek_requested = Signal(int)
    search_requested = Signal()
    manual_search_requested = Signal(str, str)
    refresh_requested = Signal()
    candidate_chosen = Signal(object)
    play_requested = Signal()
    stop_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setModal(False)
        self.setWindowTitle(tr("Letra — PyAmp"))
        self.setMinimumSize(*WINDOW_TITLE_MIN)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        self._label_track = QLabel("—")
        title_font = self._label_track.font()
        title_font.setBold(True)
        self._label_track.setFont(title_font)
        self._label_track.setWordWrap(True)
        layout.addWidget(self._label_track)

        self._list = QListWidget()
        self._list.setWordWrap(True)
        self._list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self._list, stretch=1)

        self._options = QListWidget()
        self._options.setMaximumHeight(120)
        self._options.setVisible(False)
        self._options.itemSelectionChanged.connect(self._on_candidate_selected)
        layout.addWidget(self._options)

        self._placeholder = QLabel(tr(PLACEHOLDER_TEXT))
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setWordWrap(True)
        placeholder_font = QFont(self._placeholder.font())
        placeholder_font.setPointSize(placeholder_font.pointSize() + 1)
        self._placeholder.setFont(placeholder_font)
        self._placeholder.setProperty("muted", True)

        self._search_button = QPushButton(tr("Buscar letra en internet"))
        self._search_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._search_button.clicked.connect(self._on_search_clicked)
        self._search_button.hide()

        self._manual_button = QPushButton(tr("Buscar letra manualmente…"))
        self._manual_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._manual_button.setToolTip(tr("Introduce solo el nombre y el artista"))
        self._manual_button.clicked.connect(self._on_manual_search_clicked)
        self._manual_button.hide()
        self._manual_available = False

        # Texto vacío + botón, centrados como un bloque.
        self._empty_view = QWidget()
        empty_layout = QVBoxLayout(self._empty_view)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        empty_layout.setSpacing(14)
        empty_layout.addStretch(1)
        empty_layout.addWidget(self._placeholder)
        empty_layout.addWidget(self._search_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addWidget(self._manual_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addStretch(1)
        self._empty_view.hide()
        layout.addWidget(self._empty_view, stretch=1)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)

        self._candidate_footer = QWidget()
        footer = QHBoxLayout(self._candidate_footer)
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(6)
        self._button_play = QPushButton(tr("Play"))
        self._button_play.clicked.connect(self.play_requested.emit)
        self._button_stop = QPushButton(tr("Stop"))
        self._button_stop.clicked.connect(self.stop_requested.emit)
        footer.addWidget(self._button_play)
        footer.addWidget(self._button_stop)
        footer.addStretch(1)
        self._button_cancel = QPushButton(tr("Cancelar"))
        self._button_cancel.clicked.connect(self._on_candidate_cancel)
        self._button_select = QPushButton(tr("Seleccionar"))
        self._button_select.clicked.connect(self._on_candidate_select)
        footer.addWidget(self._button_cancel)
        footer.addWidget(self._button_select)
        self._candidate_footer.setVisible(False)
        layout.addWidget(self._candidate_footer)

        self._entries: list[tuple[int, str]] = []
        self._times: list[int] = []
        self._active_row = -1
        self._track: Track | None = None
        self._candidates: list[OnlineLyrics] = []
        self._base_font = self._list.font()
        self._active_font = QFont(self._base_font)
        self._active_font.setBold(True)

        self._list.itemActivated.connect(self._on_item_activated)

    def _on_item_activated(self, item: QListWidgetItem) -> None:
        row = self._list.row(item)
        if 0 <= row < len(self._times):
            self.seek_requested.emit(self._times[row])

    def _on_search_clicked(self) -> None:
        self.search_requested.emit()

    def _on_candidate_selected(self) -> None:
        row = self._options.currentRow()
        if 0 <= row < len(self._candidates):
            self._show_candidate(row)

    def _show_candidate(self, row: int) -> None:
        if not 0 <= row < len(self._candidates):
            return
        candidate = self._candidates[row]
        text = candidate.synced.strip() or candidate.plain.strip()
        self._list.clear()
        self._entries = parse_lrc(text)
        if self._entries:
            for _position_ms, lyric in self._entries:
                self._list.addItem(lyric)
        else:
            for line in text.splitlines():
                if line.strip():
                    self._list.addItem(line.strip())
        self._times = []
        self._active_row = -1
        self._list.scrollToTop()

    def _on_candidate_cancel(self) -> None:
        self._candidates = []
        self._options.clear()
        self._options.setVisible(False)
        self._candidate_footer.setVisible(False)
        self.show_track(self._track)

    def _on_candidate_select(self) -> None:
        row = self._options.currentRow()
        if 0 <= row < len(self._candidates):
            self.candidate_chosen.emit(self._candidates[row])

    def _on_manual_search_clicked(self) -> None:
        track = self._track
        title = track.display_title if track is not None else ""
        artist = track.display_artist if track is not None else ""
        dialog = _ManualLyricsDialog(title, artist, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.manual_search_requested.emit(dialog.title_text, dialog.artist_text)

    # ------------------------------------------------------------ API pública
    @property
    def entries(self) -> list[tuple[int, str]]:
        return list(self._entries)

    @property
    def active_row(self) -> int:
        return self._active_row

    @property
    def showing_placeholder(self) -> bool:
        return not self._placeholder.isHidden()

    @property
    def search_offered(self) -> bool:
        return not self._search_button.isHidden()

    @property
    def manual_search_offered(self) -> bool:
        return not self._manual_button.isHidden()

    def set_manual_search_available(self, available: bool) -> None:
        self._manual_available = bool(available)
        self._manual_button.setVisible(self._manual_available and not self._placeholder.isHidden())

    def set_status(self, text: str) -> None:
        self._status.setText(text)

    def show_candidates(self, candidates: list[OnlineLyrics]) -> None:
        self._candidates = list(candidates)
        self._options.clear()
        for candidate in self._candidates:
            minutes = int(candidate.duration_s // 60)
            seconds = int(candidate.duration_s % 60)
            self._options.addItem(
                f"{candidate.track_name} — {candidate.artist_name} " f"({minutes}:{seconds:02d})"
            )
        self._options.setVisible(True)
        self._candidate_footer.setVisible(True)
        self._empty_view.setVisible(False)
        self._placeholder.setVisible(False)
        self._list.setVisible(True)
        self._status.setText(
            tr("Elige una de las {count} letras encontradas").format(count=len(self._candidates))
        )
        if self._candidates:
            self._options.setCurrentRow(0)
            self._show_candidate(0)

    def set_searching(self, searching: bool) -> None:
        self._search_button.setEnabled(not searching)
        self._manual_button.setEnabled(not searching)
        self._search_button.setText(
            tr("Buscando letra…") if searching else tr("Buscar letra en internet")
        )

    def show_track(self, track: Track | None) -> None:
        self._entries = []
        self._times = []
        self._active_row = -1
        self._track = track
        self._manual_available = False
        self._manual_button.hide()
        self._candidates = []
        self._options.clear()
        self._options.setVisible(False)
        self._candidate_footer.setVisible(False)
        self._list.clear()
        self._set_placeholder(False)

        if track is None or not track.path:
            self._label_track.setText("—")
            self._status.setText(tr("No hay ninguna pista en reproducción"))
            self._set_placeholder(True)
            return

        self._label_track.setText(track.display_name)
        lrc_path = find_lrc_path(track.path)
        if lrc_path is None:
            stem = Path(track.path).stem
            self._status.setText(
                tr("No encontré «{stem}.lrc» (junto al audio o en {directory})").format(
                    stem=stem, directory=LYRICS_DIR
                )
            )
            self._set_placeholder(True, offer_search=True)
            return

        try:
            text = lrc_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            logger.warning("No se pudo leer la letra %s: %s", lrc_path, exc)
            self._status.setText(
                tr("No se pudo leer {name}: {error}").format(name=lrc_path.name, error=exc)
            )
            self._set_placeholder(True, offer_search=True)
            return

        self._entries = parse_lrc(text)
        if not self._entries:
            raw = text.strip()
            if not raw:
                self._status.setText(tr("La letra está vacía"))
                self._set_placeholder(True, offer_search=True)
                return
            self._list.addItem(raw)
            self._list.scrollToTop()
            self._status.setText(
                tr("{name}: sin marcas de tiempo [mm:ss]").format(name=lrc_path.name)
            )
            return

        self._status.setText(tr("Letra: {name}").format(name=lrc_path.name))
        for _position_ms, lyric in self._entries:
            self._list.addItem(lyric)
        self._times = [position_ms for position_ms, _lyric in self._entries]
        self._list.scrollToTop()

    def _set_placeholder(self, visible: bool, *, offer_search: bool = False) -> None:
        self._placeholder.setVisible(visible)
        self._empty_view.setVisible(visible)
        self._list.setVisible(not visible)
        self._search_button.setVisible(visible and offer_search)
        self._manual_button.setVisible(visible and offer_search and self._manual_available)
        if not (visible and offer_search):
            self.set_searching(False)

    def sync_position(self, position_ms: int) -> None:
        if not self._times:
            return
        row = bisect.bisect_right(self._times, position_ms) - 1
        if row == self._active_row:
            return
        if 0 <= self._active_row < self._list.count():
            previous = self._list.item(self._active_row)
            if previous is not None:
                self._apply_style(previous, active=False)
        self._active_row = row
        if 0 <= row < self._list.count():
            item = self._list.item(row)
            if item is not None:
                self._apply_style(item, active=True)
                self._list.scrollToItem(item, QListWidget.ScrollHint.PositionAtCenter)

    def showEvent(self, event: object) -> None:
        super().showEvent(event)  # type: ignore[arg-type]
        self.refresh_requested.emit()

    def event(self, event: object) -> bool:
        if getattr(event, "type", lambda: None)() in (
            QEvent.Type.WindowActivate,
            QEvent.Type.ApplicationActivate,
        ):
            self.refresh_requested.emit()
        return bool(super().event(event))  # type: ignore[arg-type]

    def reset(self) -> None:
        self.show_track(None)

    # --------------------------------------------------------------- internas
    def _apply_style(self, item: QListWidgetItem, *, active: bool) -> None:
        item.setFont(self._active_font if active else self._base_font)
        if active:
            item.setForeground(QColor(60, 140, 255))
        else:
            item.setForeground(self._list.palette().text())
