from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.i18n import tr
from app.library.models import Track
from app.ui.cover_widget import CoverLabel

COVER_SIZE_PX = 320


class NowPlayingWindow(QDialog):

    previous_requested = Signal()
    play_pause_requested = Signal()
    next_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setModal(False)
        self.setWindowTitle(tr("Reproduciendo — PyAmp"))
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        self._cover = CoverLabel(COVER_SIZE_PX)
        layout.addWidget(self._cover, alignment=Qt.AlignmentFlag.AlignCenter)

        self._title = QLabel("—")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setWordWrap(True)
        title_font = self._title.font()
        title_font.setBold(True)
        title_font.setPointSize(title_font.pointSize() + 3)
        self._title.setFont(title_font)
        layout.addWidget(self._title)

        self._artist = QLabel("")
        self._artist.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._artist.setWordWrap(True)
        layout.addWidget(self._artist)

        controls = QHBoxLayout()
        controls.addStretch(1)
        self._button_previous = self._make_button(
            QStyle.StandardPixmap.SP_MediaSkipBackward, tr("Anterior")
        )
        self._button_play = self._make_button(QStyle.StandardPixmap.SP_MediaPlay, tr("Reproducir"))
        self._button_next = self._make_button(
            QStyle.StandardPixmap.SP_MediaSkipForward, tr("Siguiente")
        )
        for button in (self._button_previous, self._button_play, self._button_next):
            controls.addWidget(button)
        controls.addStretch(1)
        layout.addLayout(controls)

        self._button_previous.clicked.connect(self.previous_requested.emit)
        self._button_play.clicked.connect(self.play_pause_requested.emit)
        self._button_next.clicked.connect(self.next_requested.emit)

    def _make_button(self, icon: QStyle.StandardPixmap, tooltip: str) -> QToolButton:
        button = QToolButton()
        button.setIcon(self.style().standardIcon(icon))
        button.setIconSize(button.iconSize() * 2)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        return button

    def set_track(self, track: Track | None, cover_path: str | None) -> None:
        if track is None:
            self._title.setText("—")
            self._artist.setText("")
            self._cover.clear_cover()
            return
        self._title.setText(track.display_title)
        self._artist.setText(track.display_artist)
        if cover_path:
            self._cover.set_cover(cover_path)
        else:
            self._cover.clear_cover()

    def set_playing(self, playing: bool) -> None:
        icon = (
            QStyle.StandardPixmap.SP_MediaPause if playing else QStyle.StandardPixmap.SP_MediaPlay
        )
        self._button_play.setIcon(self.style().standardIcon(icon))
        self._button_play.setToolTip(tr("Pausar") if playing else tr("Reproducir"))
