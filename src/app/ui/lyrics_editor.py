from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QFontDatabase, QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.player import STATE_PLAYING, STATE_STOPPED, Player
from app.i18n import tr
from app.library.models import Track
from app.ui.lyrics_window import LRC_TIME_RE, find_lrc_path
from app.utils.paths import LYRICS_DIR

logger = logging.getLogger(__name__)

EDITOR_MIN_SIZE = (560, 620)
HINT_TEXT = (
    "Formato: una línea por frase. Para sincronizar añade marcas de tiempo "
    "«[mm:ss]» al principio de cada línea."
)
#: Refresco de los botones de línea al escribir (una reconstrucción por pausa).
LINE_REFRESH_MS = 250
#: Texto máximo de una línea en su botón.
LINE_LABEL_MAX = 60
#: La letra nueva se escribe en un temporal que reemplaza al original al cerrar.
TEMP_SUFFIX = ".tmp"


def lyrics_target_path(track: Track) -> Path:
    if track.path:
        existing = find_lrc_path(track.path)
        if existing is not None:
            return existing
        return LYRICS_DIR / f"{Path(track.path).stem}.lrc"
    return LYRICS_DIR / "sin-titulo.lrc"


def stamp_line(line: str, position_ms: int) -> str:
    """Devuelve la línea con su marca de tiempo (sustituye la anterior)."""
    text = LRC_TIME_RE.sub("", line).strip()
    minutes, seconds = divmod(max(0, int(position_ms)) // 1000, 60)
    return f"[{minutes:02d}:{seconds:02d}]{text}"


def format_clock(position_ms: int) -> str:
    minutes, seconds = divmod(max(0, int(position_ms)) // 1000, 60)
    return f"{minutes:02d}:{seconds:02d}"


class LyricsEditorDialog(QDialog):

    lyrics_saved = Signal(str)

    def __init__(
        self,
        track: Track,
        parent: QWidget | None = None,
        *,
        player: Player | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Editar letra — {title}").format(title=track.display_title))
        self.setModal(True)
        self.setMinimumSize(*EDITOR_MIN_SIZE)

        self._track = track
        self._player = player
        self._target = lyrics_target_path(track)
        #: Copia de trabajo: se reemplaza al original al cerrar la ventana.
        self._temp = self._target.with_name(self._target.name + TEMP_SUFFIX)
        self._dirty = False
        self._loading = False
        self._finished = False
        self._committed = False

        layout = QVBoxLayout(self)

        self._label_track = QLabel(track.display_name)
        title_font = self._label_track.font()
        title_font.setBold(True)
        self._label_track.setFont(title_font)
        self._label_track.setWordWrap(True)
        layout.addWidget(self._label_track)

        path_kind = tr("Existente") if self._target.is_file() else tr("Nuevo")
        self._label_path = QLabel(f"{path_kind}: {self._target}")
        self._label_path.setWordWrap(True)
        self._label_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self._label_path)

        hint = QLabel(tr(HINT_TEXT))
        hint.setWordWrap(True)
        hint.setProperty("muted", True)
        layout.addWidget(hint)

        self._editor = QPlainTextEdit()
        monospace = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self._editor.setFont(monospace)
        self._editor.setPlaceholderText(tr("Escribe aquí la letra de la canción..."))
        layout.addWidget(self._editor, stretch=1)

        # --- sincronización interactiva: una línea = un botón ---
        lines_hint = QLabel(tr("Pulsa una línea mientras suena la canción para marcar su momento"))
        lines_hint.setWordWrap(True)
        lines_hint.setProperty("muted", True)
        layout.addWidget(lines_hint)

        self._lines_host = QWidget()
        self._lines_layout = QVBoxLayout(self._lines_host)
        self._lines_layout.setContentsMargins(0, 0, 0, 0)
        self._lines_layout.setSpacing(4)
        self._lines_scroll = QScrollArea()
        self._lines_scroll.setWidgetResizable(True)
        self._lines_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._lines_scroll.setWidget(self._lines_host)
        self._lines_scroll.setMinimumHeight(110)
        self._line_buttons: dict[int, QPushButton] = {}
        layout.addWidget(self._lines_scroll, stretch=1)

        transport = QHBoxLayout()
        self._button_play = QPushButton(tr("▶ Reproducir"))
        self._button_play.setEnabled(player is not None)
        if player is not None:
            self._button_play.setToolTip(tr("Para lo que suene y reproduce esta canción"))
        self._button_play.clicked.connect(self._toggle_playback)
        transport.addWidget(self._button_play)
        self._label_position = QLabel("")
        transport.addWidget(self._label_position)
        self._label_feedback = QLabel("")
        self._label_feedback.setWordWrap(True)
        transport.addWidget(self._label_feedback, stretch=1)
        layout.addLayout(transport)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(tr("Guardar"))
        # Cerrar la ventana aplica la letra temporal: "Cancelar" solo cierra.
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cerrar"))
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(LINE_REFRESH_MS)
        self._refresh_timer.timeout.connect(self._refresh_lines)
        self._editor.textChanged.connect(self._on_text_changed)

        if player is not None:
            player.position_changed.connect(self._on_player_position)
            player.playback_state_changed.connect(self._on_player_state)
            # Mientras se edita, al terminar la canción no se pasa a la
            # siguiente: queda en pausa esperando al usuario.
            player.hold_at_end = True
            # Al editar la letra de la canción que ya está sonando, se vuelve
            # al principio para marcar las líneas desde el minuto 00:00.
            current = player.current_track
            if current is not None and current.path == track.path and player.state == STATE_PLAYING:
                player.seek(0)

        self._load_existing()
        self._refresh_lines()
        self._refresh_transport()

    # ------------------------------------------------------------ contenido
    def _load_existing(self) -> None:
        if not self._target.is_file():
            return
        try:
            text = self._target.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            logger.warning("No se pudo leer la letra %s: %s", self._target, exc)
            self._editor.setPlaceholderText(
                tr("No se pudo leer {name}: {error}").format(name=self._target.name, error=exc)
            )
            return
        self._loading = True
        self._editor.blockSignals(True)
        self._editor.setPlainText(text)
        self._editor.blockSignals(False)
        self._loading = False

    def _on_text_changed(self) -> None:
        if self._loading:
            return
        self._dirty = True
        # Refresco diferido: no se reconstruyen los botones con cada tecla.
        self._refresh_timer.start()

    @staticmethod
    def _line_label(line: str) -> str:
        return line if len(line) <= LINE_LABEL_MAX else f"{line[: LINE_LABEL_MAX - 1]}…"

    def _refresh_lines(self) -> None:
        """Dibuja un botón por cada línea no vacía de la letra."""
        scroll = self._lines_scroll.verticalScrollBar()
        scroll_value = scroll.value()
        while self._lines_layout.count():
            item = self._lines_layout.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._line_buttons.clear()
        for index, raw in enumerate(self._editor.toPlainText().split("\n")):
            line = raw.strip()
            if not line:
                continue
            button = QPushButton(self._line_label(line))
            button.setToolTip(tr("Pulsa para marcar el momento de esta línea"))
            button.clicked.connect(
                lambda _checked=False, line_index=index: self._on_line_clicked(line_index)
            )
            self._lines_layout.addWidget(button)
            self._line_buttons[index] = button
        self._lines_layout.addStretch(1)
        scroll.setValue(scroll_value)

    def _on_line_clicked(self, line_index: int) -> None:
        player = self._player
        if player is None or self._finished:
            return
        current = player.current_track
        if current is None or current.path != self._track.path or player.state != STATE_PLAYING:
            self._label_feedback.setText(
                tr("Pulsa Reproducir y vuelve a pulsar la línea cuando suene")
            )
            return
        # Se marca «in situ» con el cursor de texto: reescribir el documento
        # entero (setPlainText) movía la vista y el cursor a otro sitio.
        block = self._editor.document().findBlockByNumber(line_index)
        if not block.isValid():
            return
        position = player.position_ms()
        cursor = QTextCursor(block)
        cursor.select(QTextCursor.SelectionType.LineUnderCursor)
        stamped = stamp_line(block.text(), position)
        cursor.insertText(stamped)
        self._dirty = True
        self._save_temp()
        # Actualiza solo este botón: reconstruir toda la lista mientras se
        # pulsa desplazaba el panel de botones hacia abajo.
        button = self._line_buttons.get(line_index)
        if button is not None:
            button.setText(self._line_label(stamped))
        self._label_feedback.setText(tr("Marcada a {time}").format(time=format_clock(position)))

    # --------------------------------------------------------- transporte
    def _toggle_playback(self) -> None:
        player = self._player
        if player is None:
            return
        current = player.current_track
        if (
            current is not None
            and current.path == self._track.path
            and player.state != STATE_STOPPED
        ):
            player.toggle_pause()
            return
        # Se para lo que suene y arranca esta canción desde el principio.
        index = player.playlist.index_of_path(self._track.path)
        if index < 0:
            index = player.playlist.add(self._track)
        player.clear_resume_position()
        if not player.play_index(index):
            self._label_feedback.setText(
                tr("No se pudo reproducir {title}").format(title=self._track.display_title)
            )
            return
        self._refresh_transport()

    def _on_player_position(self, _position: int) -> None:
        self._refresh_transport()

    def _on_player_state(self, _state: str) -> None:
        self._refresh_transport()

    def _refresh_transport(self) -> None:
        player = self._player
        if player is None:
            return
        current = player.current_track
        same = current is not None and current.path == self._track.path
        playing = same and player.state == STATE_PLAYING
        self._button_play.setText(tr("⏸ Pausar") if playing else tr("▶ Reproducir"))
        if playing:
            self._label_position.setText(
                f"{format_clock(player.position_ms())} / {format_clock(player.duration_ms())}"
            )
        else:
            self._label_position.setText("")

    # -------------------------------------------------------------- guardado
    def _save_temp(self) -> None:
        try:
            self._temp.parent.mkdir(parents=True, exist_ok=True)
            self._temp.write_text(self._editor.toPlainText(), encoding="utf-8")
        except OSError as exc:
            logger.warning("No se pudo escribir la letra temporal %s: %s", self._temp, exc)

    def _commit_temp(self) -> None:
        """La letra temporal reemplaza al original (y el temporal desaparece)."""
        if self._committed:
            return
        self._committed = True
        self._refresh_timer.stop()
        if self._loading or not self._dirty:
            return
        self._save_temp()  # por si el refresco diferido no llegó a ejecutarse
        if not self._temp.is_file():
            return
        try:
            self._target.parent.mkdir(parents=True, exist_ok=True)
            self._temp.replace(self._target)
        except OSError as exc:
            logger.warning("No se pudo aplicar la letra temporal %s: %s", self._temp, exc)
            return
        logger.info("Letra temporal aplicada: %s", self._target)
        self.lyrics_saved.emit(str(self._target))

    def _on_save(self) -> None:
        try:
            self._target.parent.mkdir(parents=True, exist_ok=True)
            self._target.write_text(self._editor.toPlainText(), encoding="utf-8")
        except OSError as exc:
            logger.warning("No se pudo guardar la letra %s: %s", self._target, exc)
            QMessageBox.warning(
                self,
                tr("No se pudo guardar"),
                tr("No se pudo escribir {path}:\n{error}").format(path=self._target, error=exc),
            )
            return
        self._committed = True
        self._temp.unlink(missing_ok=True)
        self.lyrics_saved.emit(str(self._target))
        self.accept()

    # ---------------------------------------------------------- cierre
    def _finish(self) -> None:
        if self._finished:
            return
        self._finished = True
        if self._player is not None:
            self._player.hold_at_end = False
        self._commit_temp()

    def done(self, result: int) -> None:
        self._finish()
        super().done(result)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._finish()
        super().closeEvent(event)

    @property
    def target_path(self) -> Path:
        return self._target

    @property
    def temp_path(self) -> Path:
        return self._temp
