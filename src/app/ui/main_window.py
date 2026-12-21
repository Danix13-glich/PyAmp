from __future__ import annotations

import json
import logging
import os
import sys
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QEvent, QObject, QProcess, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QFontDatabase,
    QIcon,
    QKeySequence,
    QMouseEvent,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QStyle,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.core.dx1 import export_dx1, import_dx1
from app.core.player import STATE_PAUSED, STATE_PLAYING, STATE_STOPPED, Player
from app.core.playlist import audio_filter_string, collect_audio_files
from app.core.settings import (
    MEDIA_SHORTCUT_DEFAULTS,
    SHORTCUT_DEFAULTS,
    VIEW_CANCIONES,
    VIEW_DESCARGAS,
    VIEW_FAVORITOS,
    VIEW_RADIO,
    VIEW_RADIO_FAVORITOS,
    Settings,
    get_settings,
)
from app.downloads.options_dialog import DownloadOptionsDialog
from app.downloads.service import safe_filename
from app.downloads.workers import DownloadWorker
from app.i18n import set_language, tr
from app.library.covers import extract_cover
from app.library.database import LibraryDatabase, previous_month_key
from app.library.favorites_io import export_favorites, import_favorites
from app.library.metadata import format_audio_info, read_metadata, write_metadata
from app.library.models import RadioStation, Track
from app.library.scanner import ImportTrackThread, ScannerThread
from app.lyrics.online import (
    LyricsOptionsWorker,
    OnlineLyricsWorker,
    lyrics_file_is_synced,
    save_lyrics,
    shared_path,
)
from app.notifications.notifier import Notifier
from app.radio import RadioLibrary, RadioSearchWorker
from app.radio.song_search import SongDownloadWorker, SongResult, SongSearchWorker
from app.radio.station_art import StationArtWorker, station_art_path
from app.themes import (
    DEFAULT_THEME_ID,
    SYSTEM_THEME_ID,
    Theme,
    delete_all_custom_themes,
    get_theme,
    load_themes,
    reload_themes,
    tabs_stylesheet,
)
from app.ui.cover_widget import CoverLabel, save_station_placeholder
from app.ui.download_panel import DownloadPanel
from app.ui.history_window import HistoryWindow
from app.ui.lyrics_editor import LyricsEditorDialog
from app.ui.lyrics_window import LyricsWindow, find_lrc_path
from app.ui.metadata_editor import MetadataEditorDialog
from app.ui.now_playing_window import NowPlayingWindow
from app.ui.radio_panel import RadioPanel
from app.ui.settings_dialog import ERASE_OPTIONS, SettingsDialog
from app.ui.songs_table import (
    ACTION_DELETE,
    ACTION_EDIT_LYRICS,
    ACTION_EDIT_METADATA,
    ACTION_FAVORITE,
    ACTION_HIDE,
    ACTION_RENAME,
    ACTION_UNFAVORITE,
    ACTION_UNHIDE,
    SongsTable,
)
from app.ui.spectrum_widget import SPECTRUM_WIDTH_PX, SpectrumWidget
from app.ui.welcome_dialog import WelcomeDialog
from app.updates.dialog import UpdateDialog
from app.updates.workers import ReleaseCheckWorker
from app.utils.disk_saver import compress_app_data, compress_project, human_size
from app.utils.paths import COVERS_DIR, LYRICS_DIR, PLAYLISTS_DIR
from app.utils.time_format import format_duration, format_time
from app.version import __version__

logger = logging.getLogger(__name__)

WINDOW_TITLE = "PyAmp"
ERROR_TIMEOUT_MS = 10000
#: No guardar posiciones casi al principio ni casi al final de la pista.
RESUME_MIN_MS = 3000
RESUME_END_MARGIN_MS = 3000
VOLUME_SLIDER_WIDTH = 140
#: Margen para que el servidor de notificaciones muestre el aviso de reinicio.
FACTORY_RESET_CLOSE_DELAY_MS = 500

#: Separación (px) entre la ventana principal y la de letra.
LYRICS_GAP_PX = 8

#: En pantalla completa el espectrograma se lleva este peso del sobrante de la
#: cabecera (la columna de texto mantiene peso 1).
FULLSCREEN_SPECTRUM_STRETCH = 8
#: Ancho máximo de un widget de Qt (QWIDGETSIZE_MAX; PySide6 no lo exporta).
MAX_WIDGET_WIDTH = 16_777_215
#: Tope de la cabecera al maximizar: 1/3 de la ventana, pero nunca por
#: debajo de este valor para que no se recorte el contenido (carátula 64 px
#: + fila de título + slider + botones ≈ 146 px en ventana normal).
MIN_BIG_HEADER_PX = 240


class _FolderLoader(QThread):

    #: Emite la lista de rutas encontradas (llega encolada al hilo de UI).
    paths_loaded = Signal(list)

    def __init__(self, folder: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._folder = folder

    def run(self) -> None:
        try:
            paths = collect_audio_files(self._folder)
        except Exception as exc:  # noqa: BLE001 - un error de disco no debe tumbar la app
            logger.error("Error escaneando %s: %s", self._folder, exc)
            paths = []
        self.paths_loaded.emit(paths)


class ClickSlider(QSlider):
    """Deslizador horizontal que salta a la posición pulsada y permite arrastrar."""

    def _value_at(self, x: float) -> int:
        return QStyle.sliderValueFromPosition(
            self.minimum(), self.maximum(), int(x), max(1, self.width())
        )

    def _move_to(self, x: float) -> None:
        value = self._value_at(x)
        self.setValue(value)
        self.sliderMoved.emit(value)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.orientation() == (
            Qt.Orientation.Horizontal
        ):
            # setSliderDown inicia el arrastre y hace que la barra no sea
            # sobrescrita por position_changed mientras se mueve.
            self.setSliderDown(True)
            self._move_to(event.position().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self.isSliderDown():
            self._move_to(event.position().x())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.isSliderDown():
            self._move_to(event.position().x())
            # setSliderDown(False) emite sliderReleased y aplica el seek.
            self.setSliderDown(False)
            event.accept()
            return
        super().mouseReleaseEvent(event)


def _assets_dir() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    return (Path(str(base)) if base else Path(__file__).resolve().parents[3]) / "assets"


class MainWindow(QMainWindow):

    #: Peticiones MPRIS llegadas del bus (hilo ajeno → hilo de UI).
    _raise_requested = Signal()
    _quit_requested = Signal()
    _shuffle_requested = Signal(bool)
    _repeat_requested = Signal(bool)
    #: "Siguiente/anterior" desde el panel del OS o los botones Bluetooth:
    #: en radio cambian de emisora (nunca arrancan la lista de canciones).
    _mpris_next_requested = Signal()
    _mpris_prev_requested = Signal()
    #: Pulsar la notificación del historial (hilo D-Bus → hilo de UI).
    _history_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings: Settings = get_settings()
        self._factory_reset_pending = False
        self._uninstall_pending = False
        self._player = Player(settings=self._settings)

        # ÚNICO punto del programa que lanza notificaciones de escritorio.
        self._notifier = Notifier(enabled=self._settings.notifications_enabled)
        self._player.track_changed.connect(self._notifier.notify_track)
        logger.info("Notifier configurado (enabled=%s)", self._notifier.enabled)

        self._folder_loader: _FolderLoader | None = None
        self._scanner: ScannerThread | None = None
        self._scan_queue: list[str] = []
        self._auto_scan_done = False  # el escaneo automático solo corre una vez
        self._restarting = False  # guarda contra dobles reinicios
        self._library = LibraryDatabase()
        self._duration_ms = 0
        stored_folder = self._settings.last_folder
        if stored_folder and Path(stored_folder).expanduser().is_dir():
            self._last_folder = stored_folder
        else:
            self._last_folder = str(Path.home())
        self._mpris: Any = None  # MprisAdapter (solo Linux; ver _init_mpris)
        self._lyrics_window: LyricsWindow | None = None
        self._now_playing_window: NowPlayingWindow | None = None
        self._lyrics_search: OnlineLyricsWorker | None = None
        self._lyrics_options_worker: LyricsOptionsWorker | None = None
        self._lyrics_pending: Track | None = None
        # Actualiza la letra aunque Qt deje de entregar position_changed al
        # cambiar de escritorio o abrir un diálogo modal.
        self._lyrics_sync_timer = QTimer(self)
        self._lyrics_sync_timer.setInterval(250)
        self._lyrics_sync_timer.timeout.connect(self._sync_playback_ui)
        self._lyrics_sync_timer.start()
        self._radio_station: RadioStation | None = None
        self._radio_search: RadioSearchWorker | None = None
        #: Foto de la emisora en curso (guardada en resources/icons).
        self._radio_art_path = ""
        self._radio_art_url = ""
        self._art_worker: StationArtWorker | None = None
        self._pending_art_station: RadioStation | None = None
        self._radio_song_search: SongSearchWorker | None = None
        self._download_workers: set[SongDownloadWorker] = set()
        self._track_download_worker: DownloadWorker | None = None
        self._track_import_worker: ImportTrackThread | None = None
        self._update_check_worker: ReleaseCheckWorker | None = None
        #: Posición de la canción local antes de una vista previa de descarga.
        self._preview_resume: tuple[str, int] | None = None
        #: True mientras la vista activa es la de radio (oculta transporte local).
        self._radio_view = False
        self._shortcut_actions: dict[str, QAction] = {}
        self._media_shortcut_actions: dict[str, QAction] = {}
        self._theme_actions: dict[str, QAction] = {}
        #: Icono nativo de cada botón de transporte (para re-teñirlo por tema).
        self._icon_buttons: dict[QToolButton, QStyle.StandardPixmap] = {}
        self._emoji_buttons: dict[QToolButton, str] = {}
        self._theme: Theme = get_theme(self._settings.theme_id or DEFAULT_THEME_ID)
        self._active_theme: Theme = self._theme

        self._build_ui()
        self._connect_signals()
        self._restore_state()
        # MPRIS importa dbus_next (~0,1 s): se deja para después del primer
        # pintado para que la ventana aparezca antes.
        self._mpris_timer = QTimer(self)
        self._mpris_timer.setSingleShot(True)
        self._mpris_timer.timeout.connect(self._init_mpris)
        self._mpris_timer.start(50)
        self._maybe_notify_history()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.setWindowTitle(WINDOW_TITLE)
        self.setMinimumSize(480, 360)
        self.resize(self._settings.window_width, self._settings.window_height)

        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # --- cabecera estilo Winamp: carátula, texto, espectro y franja ---
        header_panel = QWidget()
        header_panel.setObjectName("headerPanel")
        header_v = QVBoxLayout(header_panel)
        header_v.setContentsMargins(10, 8, 10, 6)
        header_v.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        self._cover_label = CoverLabel()
        self._cover_label.double_clicked.connect(self._show_now_playing_window)
        top_row.addWidget(self._cover_label, alignment=Qt.AlignmentFlag.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        self._label_title = QLabel(WINDOW_TITLE)
        self._label_title.setObjectName("labelTitle")
        title_font = self._label_title.font()
        title_font.setBold(True)
        title_font.setPointSize(title_font.pointSize() + 3)
        self._label_title.setFont(title_font)
        self._label_title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._label_artist = QLabel("—")
        self._label_artist.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._label_album = QLabel("")
        self._label_album.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        text_col.addWidget(self._label_title)
        text_col.addWidget(self._label_artist)
        text_col.addWidget(self._label_album)
        # Sin este sobrante, en pantalla completa las etiquetas se repartirían
        # por toda la altura de la cabecera en lugar de quedar arriba.
        text_col.addStretch(1)
        top_row.addLayout(text_col, stretch=1)

        # Espectrograma integrado en la cabecera (a la derecha, como Winamp).
        self._spectrum = SpectrumWidget()
        self._spectrum.set_zones(self._settings.spectrum_zones)
        self._spectrum.setVisible(self._settings.show_spectrum)
        top_row.addWidget(self._spectrum, alignment=Qt.AlignmentFlag.AlignVCenter)
        header_v.addLayout(top_row)

        bottom_row = QHBoxLayout()
        self._label_format = QLabel("")
        self._label_format.setObjectName("labelFormat")
        small_font = self._label_format.font()
        small_font.setPointSize(max(7, small_font.pointSize() - 2))
        self._label_format.setFont(small_font)
        self._label_format.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        bottom_row.addWidget(self._label_format, stretch=1)
        self._label_time = QLabel("0:00 / 0:00")
        self._label_time.setObjectName("labelTime")
        fixed_font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self._label_time.setFont(fixed_font)
        bottom_row.addWidget(self._label_time)
        header_v.addLayout(bottom_row)

        # --- barra de posición dentro del recuadro (debajo del tiempo) ---
        self._slider_seek = ClickSlider(Qt.Orientation.Horizontal)
        self._slider_seek.setRange(0, 0)
        self._slider_seek.setToolTip(tr("Posición de reproducción"))
        self._slider_seek.setAccessibleName(tr("Posición"))
        self._slider_seek.sliderReleased.connect(self._on_seek_released)
        self._slider_seek.sliderMoved.connect(self._on_seek_moved)
        header_v.addWidget(self._slider_seek)

        # --- transporte dentro del recuadro: play/pausa + favorito + volumen ---
        transport_row = QHBoxLayout()
        self._button_prev = self._make_button(
            QStyle.StandardPixmap.SP_MediaSkipBackward,
            f"{tr('Anterior')} ({SHORTCUT_DEFAULTS['prev']})",
            self._on_prev,
        )
        self._button_play = self._make_button(
            QStyle.StandardPixmap.SP_MediaPlay,
            f"{tr('Reproducir')} ({SHORTCUT_DEFAULTS['play_pause']})",
            self._on_play_clicked,
        )
        self._button_next = self._make_button(
            QStyle.StandardPixmap.SP_MediaSkipForward,
            f"{tr('Siguiente')} ({SHORTCUT_DEFAULTS['next']})",
            self._on_next,
        )
        for button in (
            self._button_prev,
            self._button_play,
            self._button_next,
        ):
            transport_row.addWidget(button)

        self._button_radio_song = QToolButton()
        self._button_radio_song.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView)
        )
        self._button_radio_song.setToolTip(
            tr("Buscar en internet la canción que suena en la radio")
        )
        self._button_radio_song.setAccessibleName(tr("Buscar canción de la radio"))
        self._button_radio_song.setVisible(False)
        transport_row.addWidget(self._button_radio_song)

        self._button_radio_favorite = QToolButton()
        self._button_radio_favorite.setText("★")
        self._button_radio_favorite.setCheckable(True)
        self._button_radio_favorite.setToolTip(tr("Añadir o quitar la emisora de favoritos"))
        self._button_radio_favorite.setAccessibleName(tr("Favorito de radio"))
        self._button_radio_favorite.setVisible(False)
        self._button_radio_favorite.clicked.connect(self._on_radio_favorite_clicked)
        transport_row.addWidget(self._button_radio_favorite)

        self._button_shuffle = QToolButton()
        # El emoji se usa como imagen: Qt no pinta el texto emoji en todos
        # los equipos (Breeze/KDE lo dejaba en blanco).
        self._button_shuffle.setIcon(self._emoji_icon("shuffle"))
        self._emoji_buttons[self._button_shuffle] = "shuffle"
        self._button_shuffle.setCheckable(True)
        self._button_shuffle.setToolTip(tr("Aleatorio: siguiente pista al azar"))
        self._button_shuffle.setAccessibleName(tr("Aleatorio"))
        self._button_shuffle.setChecked(self._settings.shuffle)
        self._button_shuffle.toggled.connect(self._on_shuffle_toggled)
        transport_row.addWidget(self._button_shuffle)

        self._button_repeat = QToolButton()
        self._button_repeat.setIcon(self._emoji_icon("repeat"))
        self._emoji_buttons[self._button_repeat] = "repeat"
        self._button_repeat.setCheckable(True)
        self._button_repeat.setToolTip(tr("Repetir: repite la pista actual una vez y se desactiva"))
        self._button_repeat.setAccessibleName(tr("Repetir"))
        self._button_repeat.setChecked(self._settings.repeat)
        self._button_repeat.toggled.connect(self._on_repeat_toggled)
        transport_row.addWidget(self._button_repeat)

        self._button_speed = QToolButton()
        self._button_speed.setText(self._speed_label(self._player.speed))
        self._button_speed.setToolTip(self._speed_tooltip(self._player.speed))
        self._button_speed.setAccessibleName(tr("Velocidad de reproducción"))
        self._button_speed.clicked.connect(self._on_speed_clicked)
        transport_row.addWidget(self._button_speed)

        self._button_export_favorites = QToolButton()
        self._button_export_favorites.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_ArrowUp)
        )
        self._button_export_favorites.setToolTip(
            tr("Exportar la lista de favoritos a un archivo M3U")
        )
        self._button_export_favorites.setAccessibleName(tr("Exportar favoritos"))
        self._button_export_favorites.setVisible(False)
        transport_row.addWidget(self._button_export_favorites)

        self._button_import_favorites = QToolButton()
        self._button_import_favorites.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_ArrowDown)
        )
        self._button_import_favorites.setToolTip(
            tr("Marcar como favoritas las canciones de un archivo M3U")
        )
        self._button_import_favorites.setAccessibleName(tr("Importar favoritos"))
        self._button_import_favorites.setVisible(False)
        transport_row.addWidget(self._button_import_favorites)

        transport_row.addStretch(1)

        self._button_favorite = QToolButton()
        self._button_favorite.setText("★")
        self._button_favorite.setCheckable(True)
        self._button_favorite.setToolTip(tr("Marcar la pista actual como favorita"))
        self._button_favorite.setAccessibleName(tr("Favorito"))
        self._button_favorite.clicked.connect(self._on_favorite_clicked)
        transport_row.addWidget(self._button_favorite)

        self._button_lyrics = QToolButton()
        self._button_lyrics.setText("A")
        lyrics_font = self._button_lyrics.font()
        lyrics_font.setBold(True)
        self._button_lyrics.setFont(lyrics_font)
        self._button_lyrics.setToolTip(f"{tr('Ver letra')} ({SHORTCUT_DEFAULTS['lyrics']})")
        self._button_lyrics.setAccessibleName(tr("Ver letra"))
        self._button_lyrics.setEnabled(False)
        self._button_lyrics.clicked.connect(self._on_show_lyrics)
        transport_row.addWidget(self._button_lyrics)

        self._button_mute = QToolButton()
        self._button_mute.setCheckable(True)
        self._button_mute.setToolTip(tr("Silenciar (mute)"))
        self._button_mute.setAccessibleName(tr("Silenciar"))
        self._button_mute.toggled.connect(self._on_mute_toggled)
        transport_row.addWidget(self._button_mute)

        self._slider_volume = QSlider(Qt.Orientation.Horizontal)
        self._slider_volume.setRange(0, 100)
        self._slider_volume.setValue(self._settings.volume)
        self._slider_volume.setMinimumWidth(52)
        self._slider_volume.setMaximumWidth(VOLUME_SLIDER_WIDTH)
        self._slider_volume.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._slider_volume.setToolTip(tr("Volumen"))
        self._slider_volume.setAccessibleName(tr("Volumen"))
        self._slider_volume.valueChanged.connect(self._on_volume_slider_changed)
        transport_row.addWidget(self._slider_volume)
        header_v.addLayout(transport_row)

        # Panel oscuro fijo (el borde de la carátula es propio del widget);
        # los colores concretos los pone el tema activo (_apply_theme).
        self._header_panel = header_panel
        layout.addWidget(header_panel)

        # --- vistas a todo el ancho (menú Ver): canciones | favoritos | radio ---
        self._songs_table = SongsTable(self._library)
        self._favorites_table = SongsTable(self._library)
        self._favorites_table.set_favorites_only(True)
        show_hidden = self._settings.show_hidden
        self._songs_table.set_show_hidden(show_hidden)
        self._favorites_table.set_show_hidden(show_hidden)

        self._favorites_page = QWidget()
        favorites_layout = QVBoxLayout(self._favorites_page)
        favorites_layout.setContentsMargins(0, 0, 0, 0)
        favorites_layout.setSpacing(4)
        favorites_layout.addWidget(self._favorites_table, stretch=1)

        self._radio = RadioLibrary(self._settings)
        self._radio_panel = RadioPanel(self._radio)
        self._download_panel = DownloadPanel()
        self._stacked = QStackedWidget()
        self._stacked.addWidget(self._songs_table)  # índice 0: canciones
        self._stacked.addWidget(self._favorites_page)  # índice 1: favoritos
        self._stacked.addWidget(self._radio_panel)  # índice 2: radio
        self._stacked.addWidget(self._download_panel)  # índice 3: descargas
        layout.addWidget(self._stacked, stretch=1)

        # Referencias que usa changeEvent para agrandar la cabecera (y el
        # espectrograma) cuando la ventana pasa a pantalla completa.
        self._central_layout = layout
        self._header_v = header_v
        self._top_row = top_row
        self._header_index = layout.indexOf(header_panel)
        self._top_row_index = header_v.indexOf(top_row)
        self._spectrum_index = top_row.indexOf(self._spectrum)

        self.setCentralWidget(central)
        self._build_menus()
        self._apply_theme(self._theme, save=False)
        self._on_state_changed(STATE_STOPPED)
        self._update_mute_icon(self._settings.muted)
        self._cover_label.setVisible(self._settings.show_cover)
        self._songs_table.refresh()
        self._favorites_table.refresh()
        # La app siempre abre en Canciones, independientemente de la última
        # vista usada en la sesión anterior.
        self._set_view(VIEW_CANCIONES, save=False)

    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu(tr("&Archivo"))

        action_open_files = QAction(tr("Abrir &archivo(s)..."), self)
        action_open_files.triggered.connect(self._on_open_files)
        self._register_shortcut("open_files", action_open_files)
        file_menu.addAction(action_open_files)

        action_open_folder = QAction(tr("Abrir &carpeta..."), self)
        action_open_folder.triggered.connect(self._on_open_folder)
        self._action_open_folder = action_open_folder
        self._register_shortcut("open_folder", action_open_folder)
        file_menu.addAction(action_open_folder)

        action_find_songs = QAction(tr("Buscar canciones..."), self)
        action_find_songs.triggered.connect(self._on_find_songs)
        file_menu.addAction(action_find_songs)

        action_scan = QAction(tr("Escanear &biblioteca"), self)
        action_scan.triggered.connect(self._on_scan_library)
        self._action_scan = action_scan
        file_menu.addAction(action_scan)

        action_scan_other = QAction(tr("Escanear &otra carpeta..."), self)
        action_scan_other.triggered.connect(self._on_scan_other_folder)
        file_menu.addAction(action_scan_other)

        file_menu.addSeparator()

        action_load = QAction(tr("&Cargar playlist..."), self)
        action_load.triggered.connect(self._on_load_playlist)
        self._register_shortcut("load_playlist", action_load)
        file_menu.addAction(action_load)

        action_save = QAction(tr("&Guardar playlist como..."), self)
        action_save.triggered.connect(self._on_save_playlist)
        self._register_shortcut("save_playlist", action_save)
        file_menu.addAction(action_save)

        # «Vaciar lista» vive ahora en Ajustes → Avanzado → Eliminar datos.

        file_menu.addSeparator()

        action_quit = QAction(tr("&Salir"), self)
        action_quit.triggered.connect(self.close)
        self._register_shortcut("quit", action_quit)
        file_menu.addAction(action_quit)

        # --- menú Ver: tipo de vista (persistida en QSettings) ---
        view_menu = self.menuBar().addMenu(tr("&Ver"))
        self._action_view_canciones = QAction(tr("Canciones (&tabla)"), self)
        self._action_view_canciones.setCheckable(True)
        self._action_view_canciones.triggered.connect(lambda: self._set_view(VIEW_CANCIONES))
        self._register_shortcut("view_canciones", self._action_view_canciones)
        self._action_view_favoritos = QAction(tr("F&avoritos (★)"), self)
        self._action_view_favoritos.setCheckable(True)
        self._action_view_favoritos.triggered.connect(lambda: self._set_view(VIEW_FAVORITOS))
        self._register_shortcut("view_favoritos", self._action_view_favoritos)
        self._action_view_radio = QAction(tr("&Radio online"), self)
        self._action_view_radio.setCheckable(True)
        self._action_view_radio.triggered.connect(lambda: self._set_view(VIEW_RADIO))
        self._register_shortcut("view_radio", self._action_view_radio)
        self._action_view_radio_favorites = QAction(tr("Radios (★)"), self)
        self._action_view_radio_favorites.setCheckable(True)
        self._action_view_radio_favorites.triggered.connect(
            lambda: self._set_view(VIEW_RADIO_FAVORITOS)
        )
        self._register_shortcut("view_radio_favorites", self._action_view_radio_favorites)
        self._action_view_downloads = QAction(tr("Descargar canciones"), self)
        self._action_view_downloads.setCheckable(True)
        self._action_view_downloads.triggered.connect(lambda: self._set_view(VIEW_DESCARGAS))
        self._register_shortcut("view_downloads", self._action_view_downloads)
        view_group = QActionGroup(self)
        view_group.setExclusive(True)
        view_group.addAction(self._action_view_canciones)
        view_group.addAction(self._action_view_favoritos)
        view_group.addAction(self._action_view_radio)
        view_group.addAction(self._action_view_radio_favorites)
        view_group.addAction(self._action_view_downloads)
        view_menu.addAction(self._action_view_canciones)
        view_menu.addAction(self._action_view_favoritos)
        view_menu.addAction(self._action_view_radio)
        view_menu.addAction(self._action_view_radio_favorites)
        view_menu.addAction(self._action_view_downloads)

        view_menu.addSeparator()

        self._action_show_spectrum = QAction(tr("Mostrar es&trograma"), self)
        self._action_show_spectrum.setCheckable(True)
        self._action_show_spectrum.setChecked(self._settings.show_spectrum)
        self._action_show_spectrum.triggered.connect(self._on_toggle_spectrum)
        view_menu.addAction(self._action_show_spectrum)

        self._action_show_cover = QAction(tr("Mostrar &imagen"), self)
        self._action_show_cover.setCheckable(True)
        self._action_show_cover.setChecked(self._settings.show_cover)
        self._action_show_cover.triggered.connect(self._on_toggle_cover)
        view_menu.addAction(self._action_show_cover)

        action_lyrics = QAction(tr("Ver &letra"), self)
        action_lyrics.triggered.connect(self._on_show_lyrics)
        self._register_shortcut("lyrics", action_lyrics)
        view_menu.addAction(action_lyrics)

        # Ventana grande (Alt+F11): maximiza sin perder los botones de la
        # ventana ni tapar la barra de tareas. El estado lo refresca
        # _sync_fullscreen_layout al entrar/salir (también con el botón de
        # maximizar del escritorio, que no pasa por esta acción).
        self._action_fullscreen = QAction(tr("Ventana grande"), self)
        self._action_fullscreen.setCheckable(True)
        self._action_fullscreen.setChecked(self._is_big_window())
        self._action_fullscreen.triggered.connect(self._on_toggle_fullscreen)
        self._register_shortcut("fullscreen", self._action_fullscreen)
        view_menu.addAction(self._action_fullscreen)

        # Submenú de temas (mismo catálogo que Ajustes → Apariencia).
        self._themes_menu = view_menu.addMenu(tr("&Tema"))
        self._theme_group = QActionGroup(self)
        self._theme_group.setExclusive(True)
        self._populate_theme_menu()

        # --- menú Editar ---
        edit_menu = self.menuBar().addMenu(tr("&Editar"))

        action_edit_lyrics = QAction(tr("&Editar letra..."), self)
        action_edit_lyrics.setToolTip(tr("Editar o escribir la letra de la canción actual"))
        action_edit_lyrics.triggered.connect(self._on_edit_lyrics)
        edit_menu.addAction(action_edit_lyrics)

        action_edit_metadata = QAction(tr("Editar &metadata..."), self)
        action_edit_metadata.setToolTip(
            tr("Editar los datos de la canción actual (título, artista, álbum…)")
        )
        action_edit_metadata.triggered.connect(self._on_edit_metadata_current)
        edit_menu.addAction(action_edit_metadata)

        action_updates = QAction(tr("Buscar actuali&zaciones..."), self)
        action_updates.setToolTip(tr("Comprueba en GitHub si hay una versión nueva de PyAmp"))
        action_updates.triggered.connect(self._on_check_updates)
        edit_menu.addAction(action_updates)

        edit_menu.addSeparator()

        action_settings = QAction(tr("&Ajustes..."), self)
        action_settings.triggered.connect(self._on_open_settings)
        self._register_shortcut("settings", action_settings)
        edit_menu.addAction(action_settings)

        # --- menú Historial: ranking mensual (siempre visible) ---
        history_menu = self.menuBar().addMenu(tr("&Historial"))
        action_history = QAction(tr("Ver historial del mes"), self)
        action_history.triggered.connect(lambda: self._on_show_history("ranking"))
        history_menu.addAction(action_history)
        action_searches = QAction(tr("Ver búsquedas"), self)
        action_searches.triggered.connect(lambda: self._on_show_history("searches"))
        history_menu.addAction(action_searches)
        action_downloads = QAction(tr("Ver descargas"), self)
        action_downloads.triggered.connect(lambda: self._on_show_history("downloads"))
        history_menu.addAction(action_downloads)

        help_menu = self.menuBar().addMenu(tr("A&yuda"))
        action_welcome = QAction(tr("Guía de inicio"), self)
        action_welcome.triggered.connect(self._on_show_welcome)
        help_menu.addAction(action_welcome)

        self._build_shortcuts()

    def _register_shortcut(self, shortcut_id: str, action: QAction) -> None:
        self._shortcut_actions[shortcut_id] = action
        default = SHORTCUT_DEFAULTS[shortcut_id]
        sequence = self._settings.shortcuts.get(shortcut_id, default)
        action.setShortcut(QKeySequence(sequence))

    def _apply_shortcuts(self) -> None:
        custom = self._settings.shortcuts
        for shortcut_id, action in self._shortcut_actions.items():
            sequence = custom.get(shortcut_id, SHORTCUT_DEFAULTS[shortcut_id])
            action.setShortcut(QKeySequence(sequence))
        self._refresh_shortcut_labels()

    def _shortcut_label(self, shortcut_id: str) -> str:
        action = self._shortcut_actions.get(shortcut_id)
        if action is None:
            return SHORTCUT_DEFAULTS[shortcut_id]
        return action.shortcut().toString(QKeySequence.SequenceFormat.PortableText)

    def _refresh_shortcut_labels(self) -> None:
        prev_label = f"{tr('Anterior')} ({self._shortcut_label('prev')})"
        self._button_prev.setToolTip(prev_label)
        self._button_prev.setAccessibleName(prev_label)
        next_label = f"{tr('Siguiente')} ({self._shortcut_label('next')})"
        self._button_next.setToolTip(next_label)
        self._button_next.setAccessibleName(next_label)
        lyrics_label = f"{tr('Ver letra')} ({self._shortcut_label('lyrics')})"
        self._button_lyrics.setToolTip(lyrics_label)
        self._button_lyrics.setAccessibleName(lyrics_label)
        self._on_state_changed(self._player.state)

    def _build_shortcuts(self) -> None:
        media_actions = (
            ("media_previous", tr("Anterior (multimedia)"), self._on_prev),
            ("media_play_pause", tr("Reproducir/pausar (multimedia)"), self._on_play_clicked),
            ("media_play", tr("Reproducir (multimedia)"), self._on_play_clicked),
            ("media_pause", tr("Pausar (multimedia)"), self._on_media_pause),
            ("media_stop", tr("Detener (multimedia)"), self._on_media_stop),
            ("media_next", tr("Siguiente (multimedia)"), self._on_next),
            ("media_rewind", tr("Retroceder (multimedia)"), self._on_media_rewind),
            ("media_fast_forward", tr("Avanzar (multimedia)"), self._on_media_forward),
            ("media_volume_down", tr("Bajar volumen (multimedia)"), self._on_media_volume_down),
            ("media_volume_up", tr("Subir volumen (multimedia)"), self._on_media_volume_up),
            ("media_mute", tr("Silenciar (multimedia)"), self._on_media_mute),
            ("media_repeat", tr("Repetir (multimedia)"), self._on_media_repeat),
            ("media_shuffle", tr("Aleatorio (multimedia)"), self._on_media_shuffle),
        )
        custom = self._settings.media_shortcuts
        for shortcut_id, name, slot in media_actions:
            action = QAction(name, self)
            sequence = custom.get(shortcut_id, MEDIA_SHORTCUT_DEFAULTS[shortcut_id])
            action.setShortcut(QKeySequence(sequence) if sequence else QKeySequence())
            action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(slot)
            self.addAction(action)
            self._media_shortcut_actions[shortcut_id] = action

        for shortcut_id, name, slot in (
            ("prev", tr("Pista anterior"), self._on_prev),
            ("play_pause", tr("Reproducir/pausar"), self._on_play_clicked),
            ("next", tr("Pista siguiente"), self._on_next),
        ):
            action = QAction(name, self)
            action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(slot)
            self.addAction(action)
            self._register_shortcut(shortcut_id, action)
        self._refresh_shortcut_labels()

    def _apply_media_shortcuts(self) -> None:
        custom = self._settings.media_shortcuts
        for shortcut_id, action in self._media_shortcut_actions.items():
            sequence = custom.get(shortcut_id, MEDIA_SHORTCUT_DEFAULTS[shortcut_id])
            action.setShortcut(QKeySequence(sequence) if sequence else QKeySequence())

    def _on_media_pause(self) -> None:
        self._player.pause()

    def _on_media_stop(self) -> None:
        self._player.stop()

    def _seek_relative(self, delta_ms: int) -> None:
        if self._player.is_stream:
            return
        current = self._player.position_ms()
        duration = self._player.duration_ms()
        target = max(0, current + int(delta_ms))
        if duration > 0:
            target = min(target, duration)
        self._player.seek(target)

    def _on_media_rewind(self) -> None:
        self._seek_relative(-10_000)

    def _on_media_forward(self) -> None:
        self._seek_relative(10_000)

    def _on_media_volume_down(self) -> None:
        self._player.set_volume(self._settings.volume - 5)

    def _on_media_volume_up(self) -> None:
        self._player.set_volume(self._settings.volume + 5)

    def _on_media_mute(self) -> None:
        self._button_mute.setChecked(not self._button_mute.isChecked())

    def _on_media_repeat(self) -> None:
        self._button_repeat.toggle()

    def _on_media_shuffle(self) -> None:
        self._button_shuffle.toggle()

    def _make_button(
        self,
        icon: QStyle.StandardPixmap,
        tooltip: str,
        slot: Callable[..., Any],
    ) -> QToolButton:
        button = QToolButton()
        self._icon_buttons[button] = icon
        button.setIcon(self._transport_icon(icon))
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.clicked.connect(slot)
        return button

    def _icon_color(self) -> QColor:
        # Los temas nativos usan los botones del sistema: el color del icono
        # debe ser el del texto real del botón, no el del tema de PyAmp.
        if self._theme.native:
            return self.palette().color(QPalette.ColorRole.ButtonText)
        return QColor(self._theme.color("icon"))

    def _transport_icon(self, standard: QStyle.StandardPixmap) -> QIcon:
        base = self.style().standardIcon(standard)
        pixmap = base.pixmap(24, 24)
        if pixmap.isNull():
            return base
        painter = QPainter(pixmap)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), self._icon_color())
        painter.end()
        return QIcon(pixmap)

    def _emoji_icon(self, name: str) -> QIcon:
        path = _assets_dir() / f"{name}.png"
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return QIcon()
        painter = QPainter(pixmap)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), self._icon_color())
        painter.end()
        return QIcon(pixmap)

    def _refresh_icon_buttons(self) -> None:
        for button, standard in self._icon_buttons.items():
            button.setIcon(self._transport_icon(standard))
        for button, name in self._emoji_buttons.items():
            button.setIcon(self._emoji_icon(name))

    # --------------------------------------------------------------- señales
    def _connect_signals(self) -> None:
        player = self._player
        player.track_changed.connect(self._on_track_changed)
        player.playback_state_changed.connect(self._on_state_changed)
        player.position_changed.connect(self._on_position_changed)
        player.duration_changed.connect(self._on_duration_changed)
        player.volume_changed.connect(self._on_volume_changed)
        self._shuffle_requested.connect(self._button_shuffle.setChecked)
        self._repeat_requested.connect(self._button_repeat.setChecked)
        player.error_occurred.connect(self._on_error)
        player.repeat_consumed.connect(self._on_repeat_consumed)
        player.stream_reconnecting.connect(self._on_stream_reconnecting)
        player.stream_reconnected.connect(self._on_stream_reconnected)
        # El espectro se alimenta del audio decodificado por VLC, nunca de
        # una captura del micrófono ni de la salida del sistema.
        player.spectrum_samples.connect(self._spectrum.push_samples)
        # La biblioteca acumula estadísticas en cada cambio de pista real.
        player.track_changed.connect(self._record_library_play)

        # Peticiones MPRIS (llegan desde el hilo del bus → hilo de UI).
        self._raise_requested.connect(self._raise_and_activate)
        self._quit_requested.connect(self.close)
        self._mpris_next_requested.connect(self._on_next)
        self._mpris_prev_requested.connect(self._on_prev)
        self._history_requested.connect(self._on_show_history)

        self._songs_table.track_activated.connect(self._on_library_track_activated)
        self._songs_table.favorite_toggled.connect(self._on_favorite_row_toggled)
        self._songs_table.refresh_requested.connect(self._on_refresh_songs)
        self._songs_table.action_requested.connect(self._on_songs_action)
        self._favorites_table.track_activated.connect(self._on_library_track_activated)
        self._favorites_table.favorite_toggled.connect(self._on_favorite_row_toggled)
        self._favorites_table.refresh_requested.connect(self._on_refresh_songs)
        self._favorites_table.action_requested.connect(self._on_songs_action)
        self._button_export_favorites.clicked.connect(self._on_export_favorites)
        self._button_import_favorites.clicked.connect(self._on_import_favorites)
        self._button_radio_song.clicked.connect(self._on_search_radio_song)
        self._radio_panel.play_requested.connect(self._on_radio_play)
        self._radio_panel.stop_requested.connect(self._on_radio_stop)
        self._radio_panel.station_selected.connect(self._on_radio_selection)
        self._radio_panel.search_requested.connect(self._on_radio_search)
        self._download_panel.preview_requested.connect(self._on_download_preview)
        self._download_panel.download_requested.connect(self._on_download_requested)
        self._download_panel.status_message.connect(self._on_download_status)

        if not player.is_available:
            self.statusBar().showMessage(player.backend_error or tr("Audio no disponible"), 0)

    # ------------------------------------------------------------- acciones
    def _on_open_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            tr("Abrir archivos de audio"),
            self._last_folder,
            tr("Archivos de audio ({filters});;Todos los archivos (*)").format(
                filters=audio_filter_string()
            ),
        )
        if paths:
            self._remember_last_folder(str(Path(paths[0]).parent), persist=False)
        self._add_paths(paths)

    def _choose_directory(self, title: str) -> str | None:
        """Pide una carpeta y devuelve la actual si se acepta sin seleccionar otra.

        QFileDialog puede devolver una lista vacía al aceptar la carpeta en la
        que ya está (por ejemplo «Carpeta personal»); en ese caso se usa la
        carpeta actual del diálogo en vez de cancelar la acción.
        """
        start = self._last_folder
        if not start or not Path(start).expanduser().is_dir():
            start = str(Path.home())
        dialog = QFileDialog(self, title, start)
        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        selected = dialog.selectedFiles()
        folder = selected[0] if selected else dialog.directory().absolutePath()
        return str(folder) if folder else None

    def _on_open_folder(self) -> None:
        if self._folder_loader is not None and self._folder_loader.isRunning():
            return
        folder = self._choose_directory(tr("Abrir carpeta"))
        if not folder or not self._folder_allowed(folder):
            return
        self._remember_last_folder(folder)
        self._action_open_folder.setEnabled(False)
        self.statusBar().showMessage(tr("Escaneando {folder} ...").format(folder=folder), 0)
        loader = _FolderLoader(folder, self)
        loader.paths_loaded.connect(self._on_paths_loaded)
        loader.finished.connect(self._on_folder_finished)
        self._folder_loader = loader
        loader.start()
        # La carpeta también pasa a la biblioteca (en 2.º plano),
        # de modo que las canciones siempre aparecen en la vista Canciones.
        self._start_scan(folder)

    def _on_paths_loaded(self, paths: list) -> None:
        if not paths:
            self.statusBar().showMessage(
                tr("No se encontraron archivos de audio"), ERROR_TIMEOUT_MS
            )
            return
        self._add_paths([str(p) for p in paths])
        self.statusBar().showMessage(
            tr("{count} pistas añadidas").format(count=len(paths)), ERROR_TIMEOUT_MS
        )

    def _on_folder_finished(self) -> None:
        self._folder_loader = None
        self._action_open_folder.setEnabled(True)

    # ------------------------------------------------------ biblioteca
    def _on_scan_library(self) -> None:
        """Escanea la carpeta ya guardada, sin volver a preguntar.

        Solo abre el selector si aún no hay ninguna carpeta guardada; para
        añadir una distinta está «Archivo → Escanear otra carpeta...».
        """
        if self._scanner is not None and self._scanner.isRunning():
            return
        folders = [
            folder
            for folder in self._settings.library_folders
            if Path(folder).expanduser().is_dir()
        ]
        if not folders:
            self._on_scan_other_folder()
            return
        self._scan_queue = list(folders)
        self._start_next_scan()

    def _on_scan_other_folder(self) -> None:
        """Pide una carpeta al usuario y la escanea (para añadir otra nueva)."""
        if self._scanner is not None and self._scanner.isRunning():
            return
        folder = self._choose_directory(tr("Escanear carpeta para la biblioteca"))
        if not folder or not self._folder_allowed(folder):
            return
        self._remember_last_folder(folder)
        self._start_scan(folder)

    def _on_find_songs(self) -> None:
        """Archivo → Buscar canciones: pregunta siempre dónde buscar."""
        if self._scanner is not None and self._scanner.isRunning():
            self.statusBar().showMessage(tr("Ya hay un escaneo en curso"), ERROR_TIMEOUT_MS)
            return
        folder = self._choose_directory(tr("Buscar canciones"))
        if not folder or not self._folder_allowed(folder):
            return
        self._remember_last_folder(folder)
        self._start_scan(folder)

    def _remember_last_folder(self, folder: str, *, persist: bool = True) -> None:
        value = str(Path(folder).expanduser())
        self._last_folder = value
        if persist:
            self._settings.last_folder = value

    def _folder_allowed(self, folder: str) -> bool:
        """Comprueba que la carpeta existe y que el sistema permite leerla.

        Cualquier carpeta elegida por la persona usuaria vale si sus permisos
        reales lo permiten: no se restringe por estar fuera de la carpeta
        personal ni por ser una ruta del sistema.
        """
        try:
            resolved = Path(folder).expanduser().resolve()
        except OSError:
            resolved = Path(folder).expanduser()
        if not resolved.is_dir():
            QMessageBox.information(
                self,
                tr("Carpeta no encontrada"),
                tr("La carpeta ya no existe o no se puede abrir: {folder}").format(folder=resolved),
            )
            return False
        if not os.access(resolved, os.R_OK | os.X_OK):
            QMessageBox.information(
                self,
                tr("Sin permisos"),
                tr(
                    "PyAmp no tiene permisos para leer esa carpeta: {folder}\n"
                    "Revisa sus permisos o elige otra."
                ).format(folder=resolved),
            )
            return False
        return True

    def _start_scan(self, folder: str) -> None:
        if self._scanner is not None and self._scanner.isRunning():
            return
        self._remember_scan_folder(folder)
        self._action_scan.setEnabled(False)
        self.statusBar().showMessage(tr("Escaneando {folder} ...").format(folder=folder), 0)
        scanner = ScannerThread(self._library.path, folder, self)
        scanner.progress.connect(self._on_scan_progress)
        scanner.scan_finished.connect(self._on_scan_finished)
        scanner.scan_error.connect(self._on_error)
        self._scanner = scanner
        scanner.start()

    def _remember_scan_folder(self, folder: str) -> None:
        try:
            resolved = str(Path(folder).expanduser().resolve())
        except OSError:
            resolved = str(Path(folder).expanduser())
        folders = self._settings.library_folders
        if resolved not in folders:
            folders.append(resolved)
            self._settings.library_folders = folders

    def _on_refresh_songs(self) -> None:
        if self._scanner is not None and self._scanner.isRunning():
            self.statusBar().showMessage(tr("Ya hay un escaneo en curso"), ERROR_TIMEOUT_MS)
            return
        folders = [
            folder
            for folder in self._settings.library_folders
            if Path(folder).expanduser().is_dir()
        ]
        if not folders:
            self._songs_table.refresh()
            self._favorites_table.refresh()
            self.statusBar().showMessage(
                tr("Sin carpetas guardadas — «Archivo → Escanear biblioteca»"),
                ERROR_TIMEOUT_MS,
            )
            return
        self._scan_queue = list(folders)
        self._start_next_scan()

    def _start_next_scan(self) -> None:
        if not self._scan_queue:
            self._action_scan.setEnabled(True)
            return
        self._start_scan(self._scan_queue.pop(0))

    def _on_scan_progress(self, processed: int, current: str) -> None:
        self.statusBar().showMessage(
            tr("Escaneando… {processed} archivos ({current})").format(
                processed=processed, current=current
            ),
            0,
        )

    def _on_scan_finished(self, summary: object) -> None:
        self._scanner = None
        if self._scan_queue:
            self._start_next_scan()
        else:
            self._action_scan.setEnabled(True)
        if not isinstance(summary, dict):
            return
        message = tr(
            "Biblioteca: {added} añadidas, {updated} actualizadas, {skipped} sin cambios, "
            "{removed} eliminadas"
        ).format(
            added=summary["added"],
            updated=summary["updated"],
            skipped=summary["skipped"],
            removed=summary["removed"],
        )
        if summary.get("errors"):
            message += tr(", {errors} errores").format(errors=summary["errors"])
        if summary.get("cancelled"):
            message += tr(" (escaneo cancelado)")
        self.statusBar().showMessage(message, ERROR_TIMEOUT_MS)
        self._songs_table.refresh()
        self._favorites_table.refresh()
        if not self._scan_queue and summary.get("errors"):
            QMessageBox.warning(
                self,
                tr("Errores al escanear"),
                tr(
                    "El escaneo terminó con {errors} error(es). Revisa los archivos "
                    "dañados o sin permisos."
                ).format(errors=summary["errors"]),
            )

    def _record_library_play(self, track: object) -> None:
        if not isinstance(track, Track) or not track.path:
            return
        if not Path(track.path).is_file():  # las emisoras de radio no van a la BD
            return
        try:
            self._library.record_play_by_path(track.path)
        except Exception as exc:  # noqa: BLE001 - la música no se detiene
            logger.warning("No se pudo registrar la reproducción: %s", exc)

    def _on_library_track_activated(self, track: object, context: object) -> None:
        if not isinstance(track, Track) or not isinstance(context, list):
            return
        source = self.sender()
        tracks = [t for t in context if isinstance(t, Track)]
        if isinstance(source, SongsTable) and source.search_term:
            tracks = source.playback_tracks()
            source.clear_search()
        if not tracks:
            return
        try:
            start = tracks.index(track)
        except ValueError:
            start = 0
        self._restore_preview_resume(track)
        self._player.replace_playlist(tracks, start)
        if isinstance(source, SongsTable):
            source.select_track(track)
        logger.info(
            "Biblioteca: reproduciendo %r (%d pistas en contexto)",
            track.display_title,
            len(tracks),
        )
        self.statusBar().showMessage(
            tr("▶ {name} ({count} pistas en cola)").format(
                name=track.display_name, count=len(tracks)
            ),
            ERROR_TIMEOUT_MS,
        )

    def _cover_for(self, track: Track) -> str | None:
        if track.cover_path and Path(track.cover_path).is_file():
            return track.cover_path
        try:
            cover = extract_cover(track.path)
        except Exception as exc:  # noqa: BLE001 - la música no se detiene
            logger.debug("Sin carátula para %s: %s", track.path, exc)
            return None
        if cover:
            track.cover_path = cover
        return cover

    def _add_paths(self, paths: list[str]) -> None:
        if not paths:
            return
        was_empty = len(self._player.playlist) == 0
        tracks = self._player.add_paths(paths)
        if was_empty and tracks:
            # Primeras pistas de la sesión: empieza a sonar la primera.
            self._player.play_index(0)
        else:
            self.statusBar().showMessage(
                tr("{count} pistas en cola — ▶ para reproducir").format(count=len(tracks)),
                ERROR_TIMEOUT_MS,
            )

    def _on_load_playlist(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Cargar playlist"),
            str(PLAYLISTS_DIR),
            tr("Playlists (*.m3u *.m3u8);;Todos los archivos (*)"),
        )
        if not path:
            return
        try:
            count = self._player.load_playlist(path)
        except OSError as exc:
            self._on_error(tr("No se pudo cargar la playlist: {error}").format(error=exc))
            return
        self.statusBar().showMessage(
            tr("Playlist cargada ({count} pistas en cola)").format(count=count), ERROR_TIMEOUT_MS
        )
        if count:
            current = self._player.current_track
            if current is not None:
                self._show_track(current)

    def _on_save_playlist(self) -> None:
        if len(self._player.playlist) == 0:
            self.statusBar().showMessage(tr("La playlist está vacía"), ERROR_TIMEOUT_MS)
            return
        suggested = str(PLAYLISTS_DIR / "playlist.m3u")
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Guardar playlist como"),
            suggested,
            tr("Playlist M3U (*.m3u);;Todos los archivos (*)"),
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".m3u"
        try:
            self._player.save_playlist(path)
        except OSError as exc:
            self._on_error(tr("No se pudo guardar la playlist: {error}").format(error=exc))
            return
        self.statusBar().showMessage(
            tr("Playlist guardada en {path}").format(path=path), ERROR_TIMEOUT_MS
        )

    def _on_export_favorites(self) -> None:
        try:
            tracks = self._library.favorite_tracks()
        except Exception as exc:  # noqa: BLE001 - informar sin cerrar la app
            logger.warning("No se pudieron leer los favoritos: %s", exc)
            QMessageBox.warning(
                self,
                tr("Exportar favoritos"),
                tr("No se pudo exportar la lista de favoritos: {error}").format(error=exc),
            )
            return
        if not tracks:
            QMessageBox.information(
                self,
                tr("Exportar favoritos"),
                tr("No hay canciones favoritas para exportar."),
            )
            return
        suggested = str(Path.home() / "favoritos.m3u")
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Exportar lista de favoritos"),
            suggested,
            tr("Playlist M3U (*.m3u);;Todos los archivos (*)"),
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".m3u"
        try:
            export_favorites(tracks, path)
        except OSError as exc:
            QMessageBox.warning(
                self,
                tr("Exportar favoritos"),
                tr("No se pudo exportar la lista de favoritos: {error}").format(error=exc),
            )
            return
        self.statusBar().showMessage(
            (
                tr("Favoritos exportados en {path} (1 canción).").format(path=path)
                if len(tracks) == 1
                else tr("Favoritos exportados en {path} ({count} canciones).").format(
                    path=path, count=len(tracks)
                )
            ),
            ERROR_TIMEOUT_MS,
        )

    def _favorites_marked_message(self, count: int) -> str:
        if count == 1:
            return tr("Se marcó 1 canción como favorita.")
        return tr("Se marcaron {count} canciones como favoritas.").format(count=count)

    def _on_import_favorites(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Importar lista de favoritos"),
            str(Path.home()),
            tr("Playlists (*.m3u *.m3u8);;Todos los archivos (*)"),
        )
        if not path:
            return
        try:
            marked, missing = import_favorites(self._library, path)
        except OSError as exc:
            QMessageBox.warning(
                self,
                tr("Importar favoritos"),
                tr("No se pudo importar la lista de favoritos: {error}").format(error=exc),
            )
            return
        self._favorites_table.refresh()
        self._songs_table.refresh()
        current = self._player.current_track
        if current is not None and current.path:
            self._button_favorite.setChecked(self._library.is_favorite(current.path))
        if marked:
            self.statusBar().showMessage(
                self._favorites_marked_message(marked),
                ERROR_TIMEOUT_MS,
            )
        elif not missing:
            QMessageBox.information(
                self,
                tr("Importar favoritos"),
                tr("La lista no contiene canciones."),
            )
        if missing:
            shown = "\n".join(f"• {missing_path}" for missing_path in missing[:10])
            if len(missing) > 10:
                shown += "\n" + tr("… y {count} más").format(count=len(missing) - 10)
            intro = (
                self._favorites_marked_message(marked)
                if marked
                else tr("Ninguna canción de la lista está en tu biblioteca.")
            )
            QMessageBox.warning(
                self,
                tr("Importar favoritos"),
                intro
                + "\n\n"
                + tr("Estas canciones de la lista no están en tu biblioteca:\n\n{missing}").format(
                    missing=shown
                ),
            )
        self._ask_delete_imported_playlist(path)

    def _ask_delete_imported_playlist(self, path: str) -> None:
        source = Path(path)
        answer = QMessageBox.question(
            self,
            tr("Importar favoritos"),
            tr("¿Quieres eliminar el archivo «{name}»?").format(name=source.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            source.unlink()
        except OSError as exc:
            QMessageBox.warning(
                self,
                tr("Importar favoritos"),
                tr("No se pudo eliminar el archivo: {error}").format(error=exc),
            )
            return
        self.statusBar().showMessage(
            tr("Archivo de lista eliminado: {name}").format(name=source.name),
            ERROR_TIMEOUT_MS,
        )

    def _on_clear_playlist(self) -> None:
        self._player.stop()
        self._player.playlist.clear()
        self._label_title.setText(WINDOW_TITLE)
        self._label_artist.setText("—")
        if self._lyrics_window is not None:
            self._lyrics_window.reset()
        self.statusBar().showMessage(tr("Playlist vaciada"), ERROR_TIMEOUT_MS)

    # ------------------------------------------------------ slots del player
    def _on_track_changed(self, track: object) -> None:
        if isinstance(track, Track):
            self._show_track(track)

    def _show_track(self, track: Track) -> None:
        self._label_title.setText(track.display_title)
        self._label_title.setToolTip(track.path)
        self._label_artist.setText(track.display_artist)
        self._label_artist.setToolTip(track.path)
        self._label_album.setText(track.album or "")
        self._label_album.setVisible(bool(track.album))
        self._label_format.setText(format_audio_info(track))
        if "://" in track.path:
            if self._radio_art_path and self._radio_art_url == track.path:
                cover = self._radio_art_path
                self._cover_label.set_cover(cover)
            else:
                self._show_station_badge(track.display_title)
                cover = None
        else:
            cover = self._cover_for(track)
            self._cover_label.set_cover(cover)

        if track.duration_ms > 0:
            self._duration_ms = track.duration_ms
            self._slider_seek.setRange(0, track.duration_ms)
        self._update_time_label(self._slider_seek.value())

        self._button_favorite.setEnabled(track.path != "")
        favorite = False
        if track.path:
            try:
                favorite = self._library.is_favorite(track.path)
            except Exception as exc:  # noqa: BLE001 - la música no se detiene
                logger.debug("Sin estado de favorito: %s", exc)
        self._button_favorite.setChecked(favorite)
        self._button_lyrics.setEnabled("://" not in track.path and bool(track.path))
        self._update_now_playing(track, cover)
        if self._stacked.currentIndex() == 0:
            self._songs_table.select_track(track)
        elif self._stacked.currentIndex() == 1:
            self._favorites_table.select_track(track)

        if self._lyrics_window is not None and self._lyrics_window.isVisible():
            self._lyrics_window.show_track(track)
        if self._mpris is not None:
            self._mpris.update_metadata(cover or "")

    def _reset_header(self) -> None:
        # Cabecera en reposo: sin restos de la última canción.
        self._radio_art_path = ""
        self._radio_art_url = ""
        self._label_title.setText(WINDOW_TITLE)
        self._label_title.setToolTip("")
        self._label_artist.setText("")
        self._label_artist.setToolTip("")
        self._label_album.setText("")
        self._label_album.setVisible(False)
        self._label_format.setText("")
        self._cover_label.set_cover(None)
        self._duration_ms = 0
        self._slider_seek.setRange(0, 0)
        self._slider_seek.setValue(0)
        self._update_time_label(0)
        self._button_favorite.setEnabled(False)
        self._button_favorite.setChecked(False)
        self._button_lyrics.setEnabled(False)
        if self._now_playing_window is not None:
            self._now_playing_window.set_track(None, None)
        if self._mpris is not None:
            self._mpris.update_metadata("")

    def _on_state_changed(self, state: str) -> None:
        playing = state == STATE_PLAYING
        play_label = self._shortcut_label("play_pause")
        if playing:
            icon = QStyle.StandardPixmap.SP_MediaPause
            tooltip = f"{tr('Pausar')} ({play_label})"
        elif state == STATE_PAUSED:
            icon = QStyle.StandardPixmap.SP_MediaPlay
            tooltip = f"{tr('Reanudar')} ({play_label})"
        else:
            icon = QStyle.StandardPixmap.SP_MediaPlay
            tooltip = f"{tr('Reproducir')} ({play_label})"
        self._icon_buttons[self._button_play] = icon
        self._button_play.setIcon(self._transport_icon(icon))
        self._button_play.setToolTip(tooltip)
        self._button_play.setAccessibleName(tooltip)
        self._button_prev.setEnabled(state != STATE_STOPPED)
        self._button_next.setEnabled(state != STATE_STOPPED)
        self._spectrum.set_playing(playing)
        if self._now_playing_window is not None:
            self._now_playing_window.set_playing(playing)
        self._update_radio_song_button()
        if self._mpris is not None:
            self._mpris.update_playback_status()

    def _on_position_changed(self, position_ms: int) -> None:
        if not self._slider_seek.isSliderDown():
            self._slider_seek.setValue(position_ms)
            self._update_time_label(position_ms)
        if self._lyrics_window is not None and self._lyrics_window.isVisible():
            self._lyrics_window.sync_position(position_ms)

    def _on_duration_changed(self, duration_ms: int) -> None:
        self._duration_ms = max(0, duration_ms)
        self._slider_seek.setRange(0, self._duration_ms)
        self._update_time_label(self._slider_seek.value())

    def _on_volume_changed(self, volume: int) -> None:
        if self._slider_volume.value() != volume:
            self._slider_volume.blockSignals(True)
            self._slider_volume.setValue(volume)
            self._slider_volume.blockSignals(False)
        if self._mpris is not None:
            self._mpris.update_volume()

    def _on_error(self, message: str) -> None:
        logger.warning("UI recibe error: %s", message)
        self.statusBar().showMessage(message, ERROR_TIMEOUT_MS)

    def _on_stream_reconnecting(self, name: str) -> None:
        message = tr("Reconectando {name}…").format(name=name)
        self.statusBar().showMessage(message)
        if self._radio_view:
            self._radio_panel.show_message(message)

    def _on_stream_reconnected(self, name: str) -> None:
        message = tr("Radio reconectada: {name}").format(name=name)
        self.statusBar().showMessage(message, ERROR_TIMEOUT_MS)
        if self._radio_view:
            self._radio_panel.show_message(message)

    # ------------------------------------------------------- slots de sliders
    def _on_seek_released(self) -> None:
        self._player.seek(self._slider_seek.value())
        if self._mpris is not None:
            self._mpris.emit_seeked(self._slider_seek.value())

    def _on_seek_moved(self, value: int) -> None:
        self._update_time_label(value)

    def _on_volume_slider_changed(self, value: int) -> None:
        self._player.set_volume(value)

    def _on_mute_toggled(self, checked: bool) -> None:
        self._player.set_muted(checked)
        self._update_mute_icon(checked)

    # -------------------------------------------------------- vistas/ajustes
    def _on_play_clicked(self) -> None:
        # En radio, si no hay nada sonando, el botón retoma la última emisora
        # escuchada en lugar de arrancar la lista de canciones locales.
        if self._radio_view and self._player.state == STATE_STOPPED and not self._player.is_stream:
            self._play_last_radio()
            return
        self._player.toggle_pause()

    def _play_last_radio(self) -> bool:
        data = self._settings.last_radio_station
        if data is None:
            self.statusBar().showMessage(
                tr("Selecciona una emisora para reproducirla"), ERROR_TIMEOUT_MS
            )
            return False
        station = RadioStation(
            name=data["name"] or data["url"],
            url=data["url"],
            genre=data["genre"],
            country=data["country"],
            favicon=str(data.get("favicon", "") or ""),
        )
        self._radio_station = station
        self._on_radio_play(station)
        return self._player.state == STATE_PLAYING

    def _on_prev(self) -> None:
        # Si suena una emisora, F9/F11 cambian de emisora aunque la vista
        # activa sea Canciones o Favoritos (no cambia de vista).
        if self._player.is_stream or self._radio_view:
            self._radio_panel.select_relative(-1)
        else:
            self._player.prev()

    def _on_next(self) -> None:
        if self._player.is_stream or self._radio_view:
            self._radio_panel.select_relative(1)
        else:
            self._player.next()

    def _set_view(self, mode: str, *, save: bool = True) -> None:
        if mode == VIEW_FAVORITOS:
            self._stacked.setCurrentIndex(1)
            self._favorites_table.refresh()  # ★ puede haber cambiado
            action = self._action_view_favoritos
        elif mode in {VIEW_RADIO, VIEW_RADIO_FAVORITOS}:
            self._stacked.setCurrentIndex(2)
            self._radio_panel.set_favorites_only(mode == VIEW_RADIO_FAVORITOS)
            action = (
                self._action_view_radio_favorites
                if mode == VIEW_RADIO_FAVORITOS
                else self._action_view_radio
            )
        elif mode == VIEW_DESCARGAS:
            self._stacked.setCurrentIndex(3)
            action = self._action_view_downloads
        else:
            mode = VIEW_CANCIONES
            self._stacked.setCurrentIndex(0)
            action = self._action_view_canciones
        action.setChecked(True)
        radio_mode = mode in {VIEW_RADIO, VIEW_RADIO_FAVORITOS}
        self._update_radio_controls(radio_mode)
        favorites = mode == VIEW_FAVORITOS
        self._button_export_favorites.setVisible(favorites)
        self._button_import_favorites.setVisible(favorites)
        if radio_mode:
            # Al entrar en Radio sin reproducción no se arrastra la canción
            # anterior: la cabecera vuelve a su estado de reposo.
            if self._player.state == STATE_STOPPED and not self._player.is_stream:
                self._reset_header()
        elif mode == VIEW_DESCARGAS:
            QTimer.singleShot(0, self._download_panel.focus_query)
        elif not self._player.is_stream and self._player.current_track is not None:
            self._show_track(self._player.current_track)
        if save:
            self._settings.view_mode = mode

    def _update_radio_controls(self, radio: bool) -> None:
        # La radio no usa la barra de posición, el aleatorio, el repetir ni
        # el favorito (las emisoras no son pistas).
        self._radio_view = radio
        self._slider_seek.setVisible(not radio)
        self._button_shuffle.setVisible(not radio)
        self._button_repeat.setVisible(not radio)
        self._button_speed.setVisible(not radio)
        self._button_favorite.setVisible(not radio)
        self._button_lyrics.setVisible(not radio)
        self._button_radio_song.setVisible(radio)
        self._button_radio_favorite.setVisible(radio)
        self._update_radio_song_button()
        self._update_time_label(self._slider_seek.value())

    def _update_radio_song_button(self) -> None:
        searching = self._radio_song_search is not None and self._radio_song_search.isRunning()
        available = (
            self._radio_view
            and self._player.is_stream
            and self._player.state != STATE_STOPPED
            and not searching
        )
        self._button_radio_song.setEnabled(bool(available))

    def _on_radio_play(self, station: object) -> None:
        if not isinstance(station, RadioStation):
            return
        current = self._player.current_track
        playing_url = current.path if current is not None else ""
        if (
            self._player.is_stream
            and playing_url == station.url
            and self._player.state != STATE_STOPPED
        ):
            self.statusBar().showMessage(
                tr("Ya está sonando: {name}").format(name=station.name), ERROR_TIMEOUT_MS
            )
            return
        self._radio_station = station
        if playing_url != station.url:
            self._radio_art_path = ""
            self._radio_art_url = ""
        if self._player.play_stream(station.url, station.name, tr("Radio online")):
            self._settings.last_radio_station = {
                "name": station.name,
                "url": station.url,
                "genre": station.genre,
                "country": station.country,
                "favicon": station.favicon,
            }
            self._button_radio_favorite.setChecked(self._radio.is_favorite(station.url))
            self.statusBar().showMessage(
                tr("▶ {name} (radio)").format(name=station.name), ERROR_TIMEOUT_MS
            )
            self._start_station_art(station)

    def _on_radio_stop(self) -> None:
        self._player.stop()
        self._radio_station = None
        self._radio_art_path = ""
        self._radio_art_url = ""
        self._radio_panel.show_message(tr("Radio detenida"))

    # ------------------------------------------------------------- foto radio
    def _start_station_art(self, station: RadioStation) -> None:
        """Descarga (o recupera) la foto de la emisora para cabecera y MPRIS."""
        if self._radio_art_url == station.url and self._radio_art_path:
            return  # Ya tenemos la foto de esta emisora.
        self._radio_art_path = ""
        self._radio_art_url = ""
        worker = self._art_worker
        if worker is not None and worker.isRunning():
            # Hay una descarga en marcha: la reutilizamos para esta emisora.
            self._pending_art_station = station
            return
        self._pending_art_station = None
        worker = StationArtWorker(station)
        self._art_worker = worker
        worker.art_ready.connect(self._on_station_art_ready)
        worker.art_failed.connect(self._on_station_art_failed)
        worker.finished.connect(self._on_station_art_finished)
        worker.start()

    def _on_station_art_finished(self) -> None:
        pending = self._pending_art_station
        self._art_worker = None
        self._pending_art_station = None
        if pending is None:
            return
        if self._radio_station is not None and self._radio_station.url == pending.url:
            self._start_station_art(pending)

    def _on_station_art_ready(self, path: str) -> None:
        worker = self.sender()
        station = getattr(worker, "station", None)
        if not isinstance(station, RadioStation) or not self._is_current_station(station):
            return
        self._apply_station_art(station, path)

    def _on_station_art_failed(self, station: object) -> None:
        if not isinstance(station, RadioStation) or not self._is_current_station(station):
            return
        # Sin foto remota: guardamos el rótulo de reserva como imagen.
        target = station_art_path(station)
        saved = save_station_placeholder(
            station.name,
            self._theme.color("accent"),
            self._theme.color("accent_text"),
            target,
        )
        if saved:
            self._apply_station_art(station, str(target))

    def _is_current_station(self, station: RadioStation) -> bool:
        return (
            self._player.is_stream
            and self._radio_station is not None
            and self._radio_station.url == station.url
        )

    def _apply_station_art(self, station: RadioStation, path: str) -> None:
        self._radio_art_path = path
        self._radio_art_url = station.url
        if not self._player.is_stream:
            return
        self._cover_label.set_cover(path)
        if self._mpris is not None:
            self._mpris.update_metadata(path)

    def _refresh_station_visual(self) -> None:
        """Muestra la foto de la emisora si la tenemos; si no, su rótulo."""
        station = self._radio_station
        if self._radio_art_path and station is not None and self._radio_art_url == station.url:
            self._cover_label.setVisible(self._settings.show_cover)
            if not self._settings.show_cover:
                return
            self._cover_label.set_cover(self._radio_art_path)
            return
        if station is not None:
            self._show_station_badge(station.name)

    def _on_radio_search(self) -> None:
        if self._radio_search is not None and self._radio_search.isRunning():
            return
        self._radio_panel.set_searching(True)
        worker = RadioSearchWorker(self)
        self._radio_search = worker
        worker.finished_ok.connect(self._on_radio_search_done)
        worker.failed.connect(self._on_radio_search_failed)
        worker.finished.connect(self._on_radio_search_finished)
        worker.start()

    def _on_radio_search_done(self, stations: object) -> None:
        results = stations if isinstance(stations, list) else []
        known = {station.url for station in self._radio.stations()}
        merged = self._radio.found_stations()
        added = 0
        for station in results:
            if not isinstance(station, RadioStation) or station.url in known:
                continue
            known.add(station.url)
            merged.append(station)
            added += 1
        self._radio.set_found_stations(merged)
        self._radio_panel.refresh()
        self.statusBar().showMessage(
            tr("Se encontraron {n} emisoras").format(n=added), ERROR_TIMEOUT_MS
        )

    def _on_radio_search_failed(self, message: str) -> None:
        self.statusBar().showMessage(
            tr("No se pudieron buscar emisoras: {error}").format(error=message), ERROR_TIMEOUT_MS
        )

    def _on_radio_search_finished(self) -> None:
        self._radio_panel.set_searching(False)
        self._radio_search = None

    def _on_search_radio_song(self) -> None:
        if not self._radio_view or not self._player.is_stream:
            self.statusBar().showMessage(
                tr("Esta función solo está disponible mientras suena la radio"),
                ERROR_TIMEOUT_MS,
            )
            return
        if self._radio_song_search is not None and self._radio_song_search.isRunning():
            return
        term = self._player.stream_title()
        stream_url = ""
        if not term:
            current = self._player.current_track
            stream_url = current.path if current is not None else ""
        self._button_radio_song.setEnabled(False)
        if term:
            self.statusBar().showMessage(tr("Buscando «{term}» en internet…").format(term=term), 0)
        else:
            self.statusBar().showMessage(tr("Identificando la canción de la radio…"), 0)
        worker = SongSearchWorker(term, self, stream_url=stream_url)
        self._radio_song_search = worker
        worker.found.connect(self._on_radio_song_found)
        worker.failed.connect(self._on_radio_song_failed)
        worker.finished.connect(self._on_radio_song_search_finished)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_radio_song_found(self, result: object) -> None:
        if not isinstance(result, SongResult):
            return
        try:
            self._library.record_search(
                title=result.title,
                artist=result.artist,
                duration_ms=result.duration_ms,
                link=result.link,
                preview_url=result.preview_url,
                query=f"{result.artist} {result.title}".strip(),
            )
        except Exception as exc:  # noqa: BLE001 - la búsqueda no debe romper nada
            logger.warning("No se pudo guardar la búsqueda: %s", exc)
        duration = format_duration(result.duration_ms) if result.duration_ms > 0 else "—"
        body = tr(
            "Nombre: {name}\nArtista: {artist}\nDuración: {duration}\n"
            "Puedes verla en Historial → Búsquedas."
        ).format(
            name=result.title,
            artist=result.artist or tr("Artista desconocido"),
            duration=duration,
        )
        self._notifier.notify(tr("Canción encontrada"), body)
        self.statusBar().showMessage(
            tr("Canción encontrada: {name} — {artist}").format(
                name=result.title, artist=result.artist
            ),
            ERROR_TIMEOUT_MS,
        )

    def _on_radio_song_failed(self, message: str) -> None:
        if message:
            logger.info("Búsqueda de canción de radio falló: %s", message)
            text = tr("No se pudo buscar la canción: {error}").format(error=message)
        else:
            text = tr("No se encontró la canción en internet")
        self.statusBar().showMessage(text, ERROR_TIMEOUT_MS)
        self._notifier.notify(tr("Búsqueda de canción"), text)

    def _on_radio_song_search_finished(self) -> None:
        self._radio_song_search = None
        self._update_radio_song_button()

    def _download_folder(self) -> Path:
        candidates = [
            Path(folder).expanduser() for folder in reversed(self._settings.library_folders)
        ]
        candidates.extend((Path.home() / "Música", Path.home()))
        for path in candidates:
            if path.is_dir() and os.access(path, os.W_OK):
                return path
        return Path.home()

    def _on_download_status(self, text: str) -> None:
        self.statusBar().showMessage(text, 0)

    def _on_download_search(self, entry: object) -> None:
        if not isinstance(entry, dict):
            return
        result = SongResult(
            title=str(entry.get("title") or ""),
            artist=str(entry.get("artist") or ""),
            duration_ms=int(entry.get("duration_ms") or 0),
            link=str(entry.get("link") or ""),
            preview_url=str(entry.get("preview_url") or ""),
        )
        if not result.title:
            return
        folder = self._download_folder()
        message = tr("Descargando «{name}» en {folder}…").format(name=result.title, folder=folder)
        self.statusBar().showMessage(message, 0)
        self._download_panel.set_status(message)
        worker = SongDownloadWorker(result, folder, self)
        self._download_workers.add(worker)
        worker.progress.connect(
            lambda percent, name=result.title: self._download_panel.set_status(
                tr("Descargando {name}… {percent}%").format(name=name, percent=percent)
            )
        )
        worker.finished_ok.connect(self._on_download_finished)
        worker.failed.connect(self._on_download_failed)
        worker.finished.connect(lambda w=worker: self._on_download_worker_finished(w))
        worker.start()

    def _on_download_finished(self, path: str) -> None:
        title = ""
        artist = ""
        try:
            info = read_metadata(path)
            track = Track(
                path=path,
                title=info.title,
                artist=info.artist,
                album=info.album,
                duration_ms=info.duration_ms,
            )
            title = track.title or ""
            artist = track.artist or ""
            self._library.upsert_track(track)
            self._songs_table.refresh()
            self._favorites_table.refresh()
        except Exception as exc:  # noqa: BLE001 - el archivo ya está descargado
            logger.warning("No se pudo añadir la descarga a la biblioteca: %s", exc)
        self._record_download(path, title=title, artist=artist, source="search")
        self.statusBar().showMessage(
            tr("Canción descargada: {path}").format(path=path), ERROR_TIMEOUT_MS
        )
        self._notifier.notify(tr("Canción descargada"), Path(path).name)

    def _record_download(
        self, path: str, *, title: str = "", artist: str = "", source: str = ""
    ) -> None:
        """Anota la descarga en el historial (Ajustes → Avanzado lo puede borrar)."""
        try:
            self._library.record_download(
                path=path,
                title=title or Path(path).stem,
                artist=artist,
                source=source,
            )
        except Exception as exc:  # noqa: BLE001 - el historial no rompe descargas
            logger.warning("No se pudo registrar la descarga: %s", exc)

    def _on_download_failed(self, message: str) -> None:
        if message == "yt-dlp":
            text = tr("Falta yt-dlp: instálalo para descargar canciones automáticamente.")
        elif message == "no-file":
            text = tr("No se encontró el archivo descargado")
        else:
            text = tr("No se pudo descargar la canción: {error}").format(error=message)
        self.statusBar().showMessage(text, ERROR_TIMEOUT_MS)
        self._notifier.notify(tr("Descarga fallida"), text)

    def _on_download_worker_finished(self, worker: SongDownloadWorker) -> None:
        self._download_workers.discard(worker)
        worker.deleteLater()

    # ------------------------------------------------- descargas (Ctrl+4)
    def _on_download_preview(self, url: str, title: str, artist: str) -> None:
        current = self._player.current_track
        if (
            current is not None
            and not self._player.is_stream
            and current.path
            and "://" not in current.path
        ):
            # Guarda por dónde iba la canción local para poder volver a ella.
            self._preview_resume = (current.path, self._player.position_ms())
        if self._player.play_stream(url, title, artist):
            self.statusBar().showMessage(
                tr("▶ Escuchando vista previa: {name}").format(name=title or url),
                ERROR_TIMEOUT_MS,
            )
            preview_track = self._player.current_track
            if preview_track is not None:
                self._show_track(preview_track)

    def _restore_preview_resume(self, track: Track) -> None:
        resume = self._preview_resume
        if resume is None or resume[0] != track.path:
            return
        self._preview_resume = None
        if resume[1] > 0:
            self._player.set_resume_position(resume[1], track.path)

    def _on_download_requested(self, entry: object) -> None:
        if not isinstance(entry, dict):
            return
        url = str(entry.get("url") or "")
        title = str(entry.get("title") or "")
        if not url:
            return
        dialog = DownloadOptionsDialog(
            str(self._download_folder()), self, filename=safe_filename(title)
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        folder = dialog.folder
        fmt = dialog.fmt
        name = dialog.filename or title
        self.statusBar().showMessage(
            tr("Descargando «{name}» en {folder}…").format(name=name, folder=folder), 0
        )
        worker = DownloadWorker(url, folder, fmt, filename=dialog.filename, parent=self)
        self._track_download_worker = worker
        worker.progress_changed.connect(
            lambda percent, name=title: self._download_panel.set_status(
                tr("Descargando {name}… {percent}%").format(name=name, percent=percent)
            )
        )
        worker.download_finished.connect(self._on_track_download_finished)
        worker.failed.connect(self._on_track_download_failed)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_track_download_finished(self, path: str) -> None:
        self._track_download_worker = None
        self._download_panel.set_status(tr("Descarga completada: {path}").format(path=path))
        self.statusBar().showMessage(
            tr("Canción descargada: {path}").format(path=path), ERROR_TIMEOUT_MS
        )
        self._notifier.notify(tr("Canción descargada"), Path(path).name)
        self._record_download(path, source="downloads")
        folder = str(Path(path).parent)
        self._remember_scan_folder(folder)
        importer = ImportTrackThread(self._library.path, path, self)
        self._track_import_worker = importer
        importer.import_finished.connect(self._on_track_import_finished)
        importer.import_error.connect(self._on_track_import_failed)
        importer.finished.connect(importer.deleteLater)
        importer.start()

    def _on_track_download_failed(self, message: str) -> None:
        self._track_download_worker = None
        text = tr("No se pudo descargar la canción: {error}").format(error=message)
        self._download_panel.set_status(text)
        self.statusBar().showMessage(text, ERROR_TIMEOUT_MS)

    def _on_track_import_finished(self, path: str) -> None:
        self._track_import_worker = None
        self._songs_table.refresh()
        self._favorites_table.refresh()
        self._download_panel.set_status(tr("Añadida a la biblioteca: {path}").format(path=path))

    def _on_track_import_failed(self, message: str) -> None:
        self._track_import_worker = None
        self._download_panel.set_status(
            tr("Descargada, pero no se pudo añadir a la biblioteca: {error}").format(error=message)
        )

    def _on_radio_selection(self, station: object) -> None:
        if isinstance(station, RadioStation):
            self._radio_station = station
            self._button_radio_favorite.setChecked(self._radio.is_favorite(station.url))
            self._refresh_station_visual()

    def _on_radio_favorite_clicked(self) -> None:
        station = self._radio_station or self._radio_panel.selected_station()
        if station is None:
            self._button_radio_favorite.setChecked(False)
            return
        favorite = self._radio.toggle_favorite(station.url)
        self._radio_panel.refresh()
        self._button_radio_favorite.setChecked(favorite)
        self.statusBar().showMessage(
            (
                tr("★ {name} añadida a favoritos").format(name=station.name)
                if favorite
                else tr("★ {name} quitada de favoritos").format(name=station.name)
            ),
            ERROR_TIMEOUT_MS,
        )

    def _show_station_badge(self, name: str) -> None:
        self._cover_label.setVisible(self._settings.show_cover)
        if not self._settings.show_cover:
            return
        self._cover_label.set_station_badge(
            name, self._theme.color("accent"), self._theme.color("accent_text")
        )

    def _show_now_playing_window(self) -> None:
        window = self._now_playing_window
        if window is None:
            window = NowPlayingWindow(self)
            window.previous_requested.connect(self._on_prev)
            window.play_pause_requested.connect(self._on_play_clicked)
            window.next_requested.connect(self._on_next)
            window.destroyed.connect(self._on_now_playing_destroyed)
            self._now_playing_window = window
        track = self._player.current_track
        cover = None
        if track is not None:
            if "://" in track.path:
                if self._radio_art_url == track.path:
                    cover = self._radio_art_path or None
            else:
                cover = self._cover_for(track)
        window.set_track(track, cover)
        window.set_playing(self._player.state == STATE_PLAYING)
        window.show()
        window.raise_()
        window.activateWindow()

    def _update_now_playing(self, track: Track, cover: str | None) -> None:
        window = self._now_playing_window
        if window is not None and window.isVisible():
            window.set_track(track, cover)

    def _on_now_playing_destroyed(self, *_args: Any) -> None:
        self._now_playing_window = None

    def _on_songs_action(self, action: str, track: object) -> None:
        if not isinstance(track, Track) or not track.path:
            return
        if action == ACTION_FAVORITE:
            if not track.is_favorite:
                self._toggle_favorite(track)
        elif action == ACTION_UNFAVORITE:
            if track.is_favorite:
                self._toggle_favorite(track)
        elif action == ACTION_HIDE:
            self._set_hidden(track, True)
        elif action == ACTION_UNHIDE:
            self._set_hidden(track, False)
        elif action == ACTION_RENAME:
            self._rename_track(track)
        elif action == ACTION_DELETE:
            self._delete_track(track)
        elif action == ACTION_EDIT_METADATA:
            self._edit_track_metadata(track)
        elif action == ACTION_EDIT_LYRICS:
            self._open_lyrics_editor(track)

    def _set_hidden(self, track: Track, hidden: bool) -> None:
        try:
            self._library.set_hidden(track.path, hidden)
        except Exception as exc:  # noqa: BLE001 - la música no se detiene
            logger.warning("No se pudo ocultar/mostrar: %s", exc)
            return
        track.is_hidden = hidden
        self._songs_table.refresh()
        self._favorites_table.refresh()
        self.statusBar().showMessage(
            tr("Pista oculta") if hidden else tr("Pista visible"), ERROR_TIMEOUT_MS
        )

    def _rename_track(self, track: Track) -> None:
        source = Path(track.path)
        if not source.is_file():
            self._on_error(tr("No se encontró el archivo: {path}").format(path=track.path))
            return
        new_stem, accepted = QInputDialog.getText(
            self, tr("Renombrar"), tr("Nuevo nombre:"), text=source.stem
        )
        new_stem = str(new_stem).strip()
        if not accepted or not new_stem or new_stem == source.stem:
            return
        target = source.with_name(new_stem + source.suffix)
        if target.exists():
            self._on_error(tr("Ya existe un archivo con ese nombre"))
            return
        try:
            source.rename(target)
        except OSError as exc:
            self._on_error(tr("No se pudo renombrar: {error}").format(error=exc))
            return
        new_path = str(target)
        try:
            self._library.rename_track_path(track.path, new_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("No se pudo actualizar la ruta en la biblioteca: %s", exc)
        self._player.playlist.rename_path(track.path, new_path)
        track.path = new_path
        self._songs_table.refresh()
        self._favorites_table.refresh()
        current = self._player.current_track
        if current is not None and current.path == new_path:
            self._show_track(current)
        self.statusBar().showMessage(
            tr("Renombrado a {name}").format(name=target.name), ERROR_TIMEOUT_MS
        )

    def _delete_track(self, track: Track) -> None:
        confirm = QMessageBox.question(
            self,
            tr("Eliminar"),
            tr("¿Quitar «{name}» de la biblioteca?\n(El archivo no se borra del disco.)").format(
                name=track.display_name
            ),
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            self._library.remove_track(track.path)
        except Exception as exc:  # noqa: BLE001
            self._on_error(tr("No se pudo eliminar: {error}").format(error=exc))
            return
        self._songs_table.refresh()
        self._favorites_table.refresh()
        self.statusBar().showMessage(tr("Pista eliminada de la biblioteca"), ERROR_TIMEOUT_MS)

    def _edit_track_metadata(self, track: Track) -> None:
        dialog = MetadataEditorDialog(track, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        try:
            write_metadata(track.path, values)
        except Exception as exc:  # noqa: BLE001 - un tag no debe tumbar la app
            self._on_error(tr("No se pudo guardar la metadata: {error}").format(error=exc))
            return
        for field, value in values.items():
            setattr(track, field, value)
        try:
            self._library.update_track_fields(track.path, values)
        except Exception as exc:  # noqa: BLE001
            logger.warning("No se pudo actualizar la biblioteca: %s", exc)
        self._songs_table.refresh()
        self._favorites_table.refresh()
        current = self._player.current_track
        if current is not None and current.path == track.path:
            self._show_track(current)
        self.statusBar().showMessage(tr("Metadata actualizada"), ERROR_TIMEOUT_MS)

    def _on_open_settings(self) -> None:
        stats: dict[str, int] | None
        try:
            stats = self._library.stats()
        except Exception:  # noqa: BLE001 - la BD no debe tumbar el diálogo
            stats = None
        dialog = SettingsDialog(
            self._settings,
            notifier_backend=self._notifier.backend_name,
            version=__version__,
            library_stats=stats,
            parent=self,
            theme=self._active_theme,
        )
        dialog.apply_language.connect(self._on_apply_language)
        dialog.apply_settings.connect(self._apply_notification_settings)
        dialog.apply_appearance.connect(self._apply_appearance_from_dialog)
        dialog.apply_window_size.connect(self._apply_window_size_from_dialog)
        dialog.apply_show_hidden.connect(self._apply_show_hidden_from_dialog)
        dialog.apply_shortcuts.connect(self._apply_shortcuts_from_dialog)
        dialog.apply_media_shortcuts.connect(self._apply_media_shortcuts_from_dialog)
        dialog.apply_audio_device.connect(self._apply_audio_device_from_dialog)
        dialog.test_notification.connect(self._send_test_notification)
        dialog.factory_reset.connect(self._on_factory_reset)
        dialog.erase_data.connect(self._on_erase_data)
        dialog.erase_main_data.connect(self._on_erase_main_data)
        dialog.export_dx1_requested.connect(self._on_export_dx1)
        dialog.import_dx1_requested.connect(self._on_import_dx1)
        dialog.uninstall_requested.connect(self._on_uninstall_requested)
        self._restart_after_settings = False
        dialog.exec()
        if getattr(self, "_restart_after_settings", False):
            QTimer.singleShot(0, self._restart_app)

    # ------------------------------------------------------------- .dx1
    def _on_export_dx1(self, path: str) -> None:
        try:
            target = export_dx1(path, self._settings, self._library, self._radio)
        except OSError:
            logger.exception("no se pudo exportar la configuración")
            QMessageBox.warning(self, tr("Error"), tr("No se pudo escribir el archivo .json."))
            return
        QMessageBox.information(
            self,
            tr("Configuración exportada"),
            tr("Guardado en:\n{path}").format(path=target),
        )

    def _on_import_dx1(self, path: str) -> None:
        answer = QMessageBox.question(
            self,
            tr("Importar configuración"),
            tr("Se sustituirán los ajustes actuales por los del archivo. ¿Continuar?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            summary = import_dx1(path, self._settings)
        except (OSError, ValueError, TypeError):
            logger.exception("no se pudo importar la configuración")
            QMessageBox.warning(self, tr("Error"), tr("El archivo no es un .json válido."))
            return
        QMessageBox.information(
            self,
            tr("Configuración importada"),
            tr("{count} ajustes restaurados. PyAmp se reiniciará para aplicarlos.").format(
                count=summary["settings"]
            ),
        )
        self._restart_after_settings = True

    def _on_factory_reset(self) -> None:
        # Evita que closeEvent vuelva a escribir geometría, lista o posición.
        self._factory_reset_pending = True
        try:
            self._on_clear_playlist()
            self._library.reset()
            self._delete_saved_playlists()
            delete_all_custom_themes()
            self._settings.reset()
            self._songs_table.refresh()
            self._favorites_table.refresh()
            self._radio_panel.refresh()
            self._notifier.enabled = True
            self._notifier.notify_reset()
            logger.info("Ajustes y datos restablecidos a valores de fábrica")
            self.statusBar().showMessage(tr("PyAmp restablecido. Abre de nuevo la app."))
        except Exception as exc:  # noqa: BLE001 - no cerrar la app a medias
            self._factory_reset_pending = False
            logger.exception("No se pudo restaurar PyAmp a valores de fábrica")
            QMessageBox.critical(
                self,
                tr("Restaurar valores de fábrica"),
                tr("No se pudo completar el restablecimiento: {error}").format(error=exc),
            )
            return
        QTimer.singleShot(FACTORY_RESET_CLOSE_DELAY_MS, self._quit_after_factory_reset)

    def _quit_after_factory_reset(self) -> None:
        self.close()
        QApplication.quit()

    def _on_uninstall_requested(self) -> None:
        from app.utils.uninstaller import schedule_uninstall

        result = schedule_uninstall()
        if not result.ok:
            QMessageBox.warning(self, tr("Desinstalar PyAmp"), result.message)
            return
        # No guardar ajustes ni comprimir datos que se van a borrar al salir.
        self._uninstall_pending = True
        self.statusBar().showMessage(tr("Desinstalando PyAmp al cerrar…"))
        QTimer.singleShot(0, self._quit_after_uninstall)

    def _quit_after_uninstall(self) -> None:
        self.close()
        QApplication.quit()

    def _delete_saved_playlists(self) -> int:
        if not PLAYLISTS_DIR.is_dir():
            return 0
        removed = 0
        for pattern in ("*.m3u", "*.m3u8"):
            for path in PLAYLISTS_DIR.glob(pattern):
                try:
                    path.unlink()
                    removed += 1
                except OSError as exc:
                    logger.warning("No se pudo borrar la lista %s: %s", path, exc)
        return removed

    # ----------------------------------------------------- eliminar datos
    def _on_erase_data(self, items: list) -> None:
        """Borra los datos marcados en Ajustes → Avanzado → Eliminar datos."""
        if not items:
            return
        removed: dict[str, int] = {}
        try:
            if "favorites" in items:
                removed["favorites"] = self._library.clear_favorites()
            if "played" in items:
                removed["played"] = self._library.clear_play_history()
            if "searches" in items:
                removed["searches"] = self._library.clear_search_history()
            if "downloads" in items:
                removed["downloads"] = self._library.clear_downloads()
            if "playlists" in items:
                removed["playlists"] = (
                    self._library.clear_playlists() + self._delete_saved_playlists()
                )
            if "songs" in items:
                removed["songs"] = self._library.clear_tracks()
            if "playlist" in items:
                self._on_clear_playlist()
            if "radio" in items:
                removed["radio"] = self._clear_radio_data()
            if "lyrics" in items:
                removed["lyrics"] = self._delete_data_files(LYRICS_DIR, ("*.lrc",))
            if "covers" in items:
                removed["covers"] = self._delete_data_files(
                    COVERS_DIR, ("*.jpg", "*.jpeg", "*.png", "*.webp")
                )
        except Exception as exc:  # noqa: BLE001 - un borrado parcial no rompe la app
            logger.exception("No se pudieron borrar todos los datos")
            QMessageBox.critical(
                self,
                tr("Eliminar datos"),
                tr("No se pudo completar el borrado: {error}").format(error=exc),
            )
            return
        self._songs_table.refresh()
        self._favorites_table.refresh()
        self._radio_panel.refresh()
        self.statusBar().showMessage(self._erase_summary(removed), ERROR_TIMEOUT_MS)

    def _on_erase_main_data(self) -> None:
        # Botón rojo: los tres datos principales de golpe.
        self._on_erase_data(["radio", "favorites", "songs"])

    def _erase_summary(self, removed: dict[str, int]) -> str:
        labels = dict(ERASE_OPTIONS)
        parts = [f"{tr(labels.get(key, key))}: {count}" for key, count in removed.items() if count]
        if not parts:
            return tr("No había datos que borrar")
        return tr("Eliminado — ") + ", ".join(parts)

    def _clear_radio_data(self) -> int:
        if self._player.is_stream:
            self._on_radio_stop()  # solo se detiene si estaba sonando una emisora
        try:
            found = json.loads(self._settings.radio_found or "[]")
            custom = json.loads(self._settings.radio_stations or "[]")
            removed = len(found) + len(custom)
        except (TypeError, ValueError):
            removed = 0
        self._settings.radio_found = "[]"
        self._settings.radio_stations = "[]"
        self._settings.radio_overrides = "{}"
        self._settings.radio_hidden = "[]"
        self._settings.last_radio_station = None
        self._radio_station = None
        return removed

    @staticmethod
    def _delete_data_files(directory: Path, patterns: tuple[str, ...]) -> int:
        if not directory.is_dir():
            return 0
        removed = 0
        for pattern in patterns:
            for path in directory.glob(pattern):
                try:
                    path.unlink()
                    removed += 1
                except OSError as exc:
                    logger.warning("No se pudo borrar %s: %s", path, exc)
        return removed

    def _on_apply_language(self, code: str) -> None:
        language = str(code).strip().lower()
        if language == self._settings.language:
            return
        self._settings.language = language
        set_language(language)
        QTimer.singleShot(0, self._restart_app)

    def _restart_app(self) -> None:
        if getattr(self, "_restarting", False):
            return  # ya se está reiniciando (evita dos procesos a la vez)
        self._restarting = True
        program = sys.executable
        if getattr(sys, "frozen", False):  # binario de PyInstaller
            args = list(sys.argv[1:])
        else:
            args = [str(Path(sys.argv[0]).resolve()), *sys.argv[1:]]
        logger.info("Reiniciando PyAmp (%s)", program)
        QProcess.startDetached(program, args)
        QApplication.quit()

    def _apply_appearance_from_dialog(
        self, theme_id: str, spectrum: bool, cover: bool, zones: int
    ) -> None:
        reload_themes()
        self._populate_theme_menu()
        # El tema nunca se aplica en caliente: se guarda en la RAM y se
        # reinicia la app (ver _change_theme).
        self._change_theme(str(theme_id))
        self._settings.spectrum_zones = zones
        self._spectrum.set_zones(zones)
        if bool(spectrum) != self._action_show_spectrum.isChecked():
            self._action_show_spectrum.setChecked(bool(spectrum))
            self._on_toggle_spectrum(bool(spectrum))
        if bool(cover) != self._action_show_cover.isChecked():
            self._action_show_cover.setChecked(bool(cover))
            self._on_toggle_cover(bool(cover))

    def _apply_window_size_from_dialog(self, width: int, height: int) -> None:
        self._settings.window_width = int(width)
        self._settings.window_height = int(height)
        # Si estaba maximizada, resize() no tiene efecto visible.
        if self.isMaximized() or self.isFullScreen():
            self.showNormal()
        self.resize(self._settings.window_width, self._settings.window_height)
        # La geometría guardada tiene prioridad al arrancar. Si no se
        # actualiza aquí, el tamaño elegido se pierde al reiniciar.
        QTimer.singleShot(0, self._store_window_geometry)
        self.statusBar().showMessage(
            tr("Tamaño de ventana: {width}×{height}").format(
                width=self._settings.window_width, height=self._settings.window_height
            ),
            ERROR_TIMEOUT_MS,
        )

    def _store_window_geometry(self) -> None:
        self._settings.window_geometry = self.saveGeometry()

    def _apply_show_hidden_from_dialog(self, show_hidden: bool) -> None:
        self._settings.show_hidden = bool(show_hidden)
        self._songs_table.set_show_hidden(bool(show_hidden))
        self._favorites_table.set_show_hidden(bool(show_hidden))
        self.statusBar().showMessage(
            tr("Mostrando archivos ocultos") if show_hidden else tr("Ocultando archivos ocultos"),
            ERROR_TIMEOUT_MS,
        )

    def _apply_shortcuts_from_dialog(self, mapping: dict) -> None:
        clean = {key: str(value) for key, value in dict(mapping).items()}
        self._settings.shortcuts = clean
        self._apply_shortcuts()
        self.statusBar().showMessage(tr("Atajos de teclado actualizados"), ERROR_TIMEOUT_MS)

    def _apply_media_shortcuts_from_dialog(self, mapping: dict) -> None:
        clean = {key: str(value) for key, value in dict(mapping).items()}
        self._settings.media_shortcuts = clean
        self._apply_media_shortcuts()
        self.statusBar().showMessage(tr("Botones multimedia actualizados"), ERROR_TIMEOUT_MS)

    def _apply_audio_device_from_dialog(self, device: str) -> None:
        self._settings.audio_device = device
        self._player.set_audio_device(device)
        self.statusBar().showMessage(tr("Salida de audio actualizada"), ERROR_TIMEOUT_MS)

    # ------------------------------------------------------- actualizaciones
    def _on_check_updates(self) -> None:
        if self._update_check_worker is not None:
            return
        self.statusBar().showMessage(tr("Buscando actualizaciones…"), 0)
        worker = ReleaseCheckWorker(self)
        self._update_check_worker = worker
        worker.update_found.connect(self._on_update_found)
        worker.no_update.connect(self._on_no_update)
        worker.failed.connect(self._on_update_failed)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_update_found(self, release: dict) -> None:
        self._update_check_worker = None
        dialog = UpdateDialog(release, self)
        dialog.exec()

    def _on_no_update(self, current: str) -> None:
        self._update_check_worker = None
        self.statusBar().showMessage(
            tr("Estás al día: PyAmp {version} es la última versión.").format(version=current),
            ERROR_TIMEOUT_MS,
        )

    def _on_update_failed(self, message: str) -> None:
        self._update_check_worker = None
        self.statusBar().showMessage(
            tr("No se pudo comprobar si hay actualizaciones: {error}").format(error=message),
            ERROR_TIMEOUT_MS,
        )

    def _apply_notification_settings(self, enabled: bool) -> None:
        self._settings.notifications_enabled = enabled
        self._notifier.enabled = enabled
        self.statusBar().showMessage(
            tr("Notificaciones activadas") if enabled else tr("Notificaciones desactivadas"),
            ERROR_TIMEOUT_MS,
        )
        logger.info("Ajustes de notificación aplicados (enabled=%s)", enabled)

    def _send_test_notification(self) -> None:
        try:
            self._notifier.notify(tr("Notificación de prueba"), tr("PyAmp funciona correctamente"))
        except Exception as exc:  # noqa: BLE001 - nunca romper la UI
            logger.warning("Notificación de prueba falló: %s", exc)
            self.statusBar().showMessage(
                tr("La notificación falló: {error}").format(error=exc), ERROR_TIMEOUT_MS
            )
        else:
            self.statusBar().showMessage(tr("Notificación de prueba enviada"), ERROR_TIMEOUT_MS)

    def _on_favorite_clicked(self) -> None:
        track = self._player.current_track
        if track is None or not track.path:
            self._button_favorite.setChecked(False)
            return
        self._toggle_favorite(track)

    def _on_favorite_row_toggled(self, track: object) -> None:
        if isinstance(track, Track) and track.path:
            self._toggle_favorite(track)

    def _toggle_favorite(self, track: Track) -> None:
        try:
            favorite = self._library.toggle_favorite(track.path)
        except Exception as exc:  # noqa: BLE001 - la música no se detiene
            logger.warning("No se pudo alternar el favorito: %s", exc)
            self.statusBar().showMessage(
                tr("Favorito no guardado: {error}").format(error=exc), ERROR_TIMEOUT_MS
            )
            return
        current = self._player.current_track
        if current is not None and current.path == track.path:
            self._button_favorite.setChecked(favorite)
        # Aplazado: evitar reset del modelo dentro de la señal activated.
        QTimer.singleShot(0, self._songs_table.refresh)
        QTimer.singleShot(0, self._favorites_table.refresh)
        self.statusBar().showMessage(
            tr("★ Añadida a favoritos") if favorite else tr("★ Quitada de favoritos"),
            ERROR_TIMEOUT_MS,
        )

    # -------------------------------------------------- Ver/espectro/letra
    def _on_toggle_spectrum(self, checked: bool) -> None:
        self._settings.show_spectrum = checked
        self._spectrum.setVisible(checked)
        # Sin espectrograma visible la cabecera no se agranda en fullscreen.
        self._sync_fullscreen_layout()
        if checked:
            self._spectrum.set_playing(self._player.state == STATE_PLAYING)
        else:
            self._spectrum.set_playing(False)
            self._spectrum.shutdown()  # no dejar captura corriendo oculta
        self.statusBar().showMessage(
            tr("Espectrograma visible") if checked else tr("Espectrograma oculto"),
            ERROR_TIMEOUT_MS,
        )

    def _on_toggle_cover(self, checked: bool) -> None:
        self._settings.show_cover = checked
        self._cover_label.setVisible(checked)
        if checked and self._radio_station is not None:
            self._refresh_station_visual()
        self.statusBar().showMessage(
            tr("Imagen visible") if checked else tr("Imagen oculta"), ERROR_TIMEOUT_MS
        )

    # ------------------------------------------------------------ temas (0.1.6)
    def _populate_theme_menu(self) -> None:
        self._themes_menu.clear()
        for action in list(self._theme_actions.values()):
            self._theme_group.removeAction(action)
        self._theme_actions.clear()
        for theme in load_themes().values():
            action = QAction(theme.name, self)
            action.setCheckable(True)
            action.setData(theme.id)
            action.triggered.connect(lambda checked=False, tid=theme.id: self._change_theme(tid))
            self._theme_group.addAction(action)
            self._themes_menu.addAction(action)
            self._theme_actions[theme.id] = action
        active = self._theme_actions.get(self._theme.id)
        if active is not None:
            active.setChecked(True)

    def _apply_theme_id(self, theme_id: str) -> None:
        self._apply_theme(get_theme(theme_id), save=True)

    def _change_theme(self, theme_id: str) -> None:
        """Aplica el tema al instante, sin cerrar ni reiniciar PyAmp."""
        theme_id = str(theme_id or "").strip()
        if not theme_id or theme_id == self._settings.theme_id:
            return
        self._apply_theme(get_theme(theme_id), save=True)
        self.statusBar().showMessage(tr("Tema aplicado"), 3000)

    def _apply_theme(self, theme: Theme, *, save: bool = True) -> None:
        self._theme = theme
        active = theme
        if theme.id == SYSTEM_THEME_ID:
            active = replace(theme, colors={**theme.colors, **self._system_palette_colors()})
        self._active_theme = active
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(theme.qss + tabs_stylesheet(active))
            for widget in app.allWidgets():
                if isinstance(widget, QTabWidget):
                    widget.setStyleSheet(tabs_stylesheet(active))
        self._header_panel.setStyleSheet(active.header_stylesheet())
        self._spectrum.set_hue(theme.spectrum_hue)
        # El fondo del espectro iguala el de la cabecera (como en Verde terminal):
        # así Arena clara y los temas personalizados no muestran costura.
        self._spectrum.set_spectrum_colors(active.color("header_bg"), active.color("spectrum_line"))
        self._refresh_icon_buttons()
        self._repolish_widgets()
        action = self._theme_actions.get(theme.id)
        if action is not None:
            action.setChecked(True)
        if save:
            self._settings.theme_id = theme.id
        if self._radio_station is not None:
            self._refresh_station_visual()
        logger.info("Tema aplicado: %s (%s)", theme.name, theme.id)

    def _repolish_widgets(self) -> None:
        app = QApplication.instance()
        if not isinstance(app, QApplication):
            return
        for widget in app.allWidgets():
            style = widget.style()
            style.unpolish(widget)
            style.polish(widget)
            widget.update()

    def _system_palette_colors(self) -> dict[str, str]:
        """Colores de cabecera que siguen el claro/oscuro nativo del sistema."""
        palette = self.palette()
        window = palette.color(QPalette.ColorRole.Window).name()
        text = palette.color(QPalette.ColorRole.WindowText).name()
        base = palette.color(QPalette.ColorRole.Base).name()
        button = palette.color(QPalette.ColorRole.Button).name()
        highlight = palette.color(QPalette.ColorRole.Highlight).name()
        highlighted_text = palette.color(QPalette.ColorRole.HighlightedText).name()
        mid = palette.color(QPalette.ColorRole.Mid).name()
        muted = palette.color(QPalette.ColorRole.PlaceholderText)
        muted_name = muted.name() if muted.isValid() and muted.alpha() > 0 else text
        return {
            "header_bg": window,
            "header_title": text,
            "header_label": muted_name,
            "header_format": muted_name,
            "header_time": text,
            "spectrum_bg": window,
            "spectrum_line": highlight,
            "window_bg": window,
            "window_text": text,
            "surface_bg": base,
            "surface_alt": button,
            "text_muted": muted_name,
            "button_bg": button,
            "button_hover": mid,
            "button_border": mid,
            "border": mid,
            "accent": highlight,
            "accent_text": highlighted_text,
            "slider_groove": mid,
            "slider_handle": highlight,
        }

    # ------------------------------------------------- 0.1.6: aleatorio/repetir
    def _on_shuffle_toggled(self, checked: bool) -> None:
        self._player.shuffle = checked
        if self._mpris is not None:
            self._mpris.update_shuffle()
        self.statusBar().showMessage(
            tr("Aleatorio activado") if checked else tr("Aleatorio desactivado"), ERROR_TIMEOUT_MS
        )

    def _on_repeat_toggled(self, checked: bool) -> None:
        self._player.repeat = checked
        if self._mpris is not None:
            self._mpris.update_loop_status()
        self.statusBar().showMessage(
            tr("Repetición activada") if checked else tr("Repetición desactivada"), ERROR_TIMEOUT_MS
        )

    def _speed_label(self, speed: float) -> str:
        return f"{speed:g}x"

    def _speed_tooltip(self, speed: float) -> str:
        return tr("Velocidad de reproducción: {speed}").format(speed=self._speed_label(speed))

    def _on_speed_clicked(self) -> None:
        speed = self._player.cycle_speed()
        self._button_speed.setText(self._speed_label(speed))
        self._button_speed.setToolTip(self._speed_tooltip(speed))
        self.statusBar().showMessage(
            tr("Velocidad {speed}").format(speed=self._speed_label(speed)),
            ERROR_TIMEOUT_MS,
        )

    def _on_repeat_consumed(self) -> None:
        # El reproductor repitió la pista una vez y desactivó el repetir.
        self._button_repeat.blockSignals(True)
        self._button_repeat.setChecked(False)
        self._button_repeat.blockSignals(False)
        if self._mpris is not None:
            self._mpris.update_loop_status()
        self.statusBar().showMessage(
            tr("Repetición desactivada (repetida una vez)"), ERROR_TIMEOUT_MS
        )

    # ------------------------------------------------------------- historial
    def _on_show_history(self, tab: str | bool = "ranking") -> None:
        # Con la llave de administrador desbloqueada no hay espera: el
        # ranking del mes se ve al instante («lo que tarda tiempo»).
        unlocked = bool(getattr(self, "_admin_unlocked", False))
        ready = datetime.now().day == 1 or unlocked
        entries = self._library.monthly_top(previous_month_key(), 10) if ready else []
        searches = self._library.search_history()
        try:
            downloads = self._library.download_history()
        except Exception:  # noqa: BLE001 - la ventana no debe romperse
            downloads = []
        window = HistoryWindow(
            entries,
            ready=ready,
            searches=searches,
            downloads=downloads,
            parent=self,
            theme=self._active_theme,
        )
        window.delete_requested.connect(self._on_history_delete_search)
        window.delete_download_requested.connect(self._on_history_delete_download)
        window.download_requested.connect(self._on_download_search)
        window.clear_searches_requested.connect(self._on_clear_searches)
        window.clear_downloads_requested.connect(self._on_clear_downloads)
        window.clear_history_requested.connect(self._on_clear_history)
        window.show_tab(tab if isinstance(tab, str) else "ranking")
        window.exec()

    def _on_history_delete_download(self, download_id: int) -> None:
        try:
            removed = self._library.delete_download(download_id)
        except Exception as exc:  # noqa: BLE001 - la ventana no debe romperse
            logger.warning("No se pudo eliminar la descarga: %s", exc)
            self.statusBar().showMessage(
                tr("No se pudo eliminar la descarga: {error}").format(error=exc),
                ERROR_TIMEOUT_MS,
            )
            return
        self.statusBar().showMessage(
            tr("Descarga eliminada") if removed else tr("La descarga ya no existía"),
            ERROR_TIMEOUT_MS,
        )

    def _on_clear_searches(self) -> None:
        try:
            removed = self._library.clear_search_history()
        except Exception as exc:  # noqa: BLE001 - la ventana no debe romperse
            logger.warning("No se pudieron eliminar las búsquedas: %s", exc)
            self.statusBar().showMessage(
                tr("No se pudieron eliminar las búsquedas: {error}").format(error=exc),
                ERROR_TIMEOUT_MS,
            )
            return
        self.statusBar().showMessage(
            tr("{count} búsquedas eliminadas").format(count=removed), ERROR_TIMEOUT_MS
        )

    def _on_clear_downloads(self) -> None:
        try:
            removed = self._library.clear_downloads()
        except Exception as exc:  # noqa: BLE001 - la ventana no debe romperse
            logger.warning("No se pudieron eliminar las descargas: %s", exc)
            self.statusBar().showMessage(
                tr("No se pudieron eliminar las descargas: {error}").format(error=exc),
                ERROR_TIMEOUT_MS,
            )
            return
        self.statusBar().showMessage(
            tr("{count} descargas eliminadas").format(count=removed), ERROR_TIMEOUT_MS
        )

    def _on_clear_history(self) -> None:
        try:
            removed = self._library.clear_play_history()
        except Exception as exc:  # noqa: BLE001 - la ventana no debe romperse
            logger.warning("No se pudo borrar el historial: %s", exc)
            self.statusBar().showMessage(
                tr("No se pudo borrar el historial: {error}").format(error=exc),
                ERROR_TIMEOUT_MS,
            )
            return
        self.statusBar().showMessage(
            tr("{count} reproducciones borradas").format(count=removed), ERROR_TIMEOUT_MS
        )

    def _on_history_delete_search(self, search_id: int) -> None:
        try:
            removed = self._library.delete_search(search_id)
        except Exception as exc:  # noqa: BLE001 - la ventana no debe romperse
            logger.warning("No se pudo eliminar la búsqueda: %s", exc)
            self.statusBar().showMessage(
                tr("No se pudo eliminar la búsqueda: {error}").format(error=exc),
                ERROR_TIMEOUT_MS,
            )
            return
        self.statusBar().showMessage(
            tr("Búsqueda eliminada") if removed else tr("La búsqueda ya no existía"),
            ERROR_TIMEOUT_MS,
        )

    def _maybe_notify_history(self) -> None:
        # El día 1 de cada mes se avisa; al pulsar la notificación se abre el
        # ranking del último mes terminado. Solo una vez por mes.
        now = datetime.now()
        if now.day != 1 or not self._notifier.enabled:
            return
        month = now.strftime("%Y-%m")
        if self._settings.history_notified_month == month:
            return
        try:
            self._notifier.notify_history(self._history_requested.emit)
        except Exception as exc:  # noqa: BLE001 - nunca romper el arranque
            logger.warning("Aviso del historial falló: %s", exc)
        else:
            self._settings.history_notified_month = month

    # ------------------------------------------------ 0.1.6: editor de letras
    def _on_edit_lyrics(self) -> None:
        track = self._player.current_track
        if track is None or not track.path or "://" in track.path:
            self.statusBar().showMessage(
                tr("Reproduce una canción para editar su letra"),
                ERROR_TIMEOUT_MS,
            )
            return
        self._open_lyrics_editor(track)

    def _open_lyrics_editor(self, track: Track) -> None:
        if not track.path or "://" in track.path:
            return
        dialog = LyricsEditorDialog(track, self, player=self._player)
        dialog.lyrics_saved.connect(self._on_lyrics_saved)
        dialog.exec()

    def _on_edit_metadata_current(self) -> None:
        track = self._player.current_track
        if track is None or not track.path or "://" in track.path:
            self.statusBar().showMessage(
                tr("Reproduce una canción para editar su metadata"),
                ERROR_TIMEOUT_MS,
            )
            return
        self._edit_track_metadata(track)

    def _selected_track(self) -> Track | None:
        current = self._stacked.currentWidget()
        if current is self._favorites_page:
            selected = self._favorites_table.selected_track()
        elif current is self._songs_table:
            selected = self._songs_table.selected_track()
        else:
            selected = None
        return selected if selected is not None else self._player.current_track

    def _on_lyrics_saved(self, path: str) -> None:
        self.statusBar().showMessage(
            tr("Letra guardada en {path}").format(path=path), ERROR_TIMEOUT_MS
        )
        track = self._player.current_track
        if (
            self._lyrics_window is not None
            and self._lyrics_window.isVisible()
            and track is not None
        ):
            self._lyrics_window.show_track(track)

    def _needs_online_lyrics(self, track: Track) -> bool:
        if not track.path or "://" in track.path:
            return False
        existing = find_lrc_path(track.path)
        return existing is None or not lyrics_file_is_synced(existing)

    def _ensure_online_lyrics(self, track: Track) -> None:
        if not self._needs_online_lyrics(track):
            return
        if self._lyrics_search is not None and self._lyrics_search.isRunning():
            # Solo se guarda la última pista: las respuestas viejas se ignoran.
            # Si ya se está buscando esta misma pista, no se encola otra vez.
            if self._lyrics_search.track_path != track.path:
                self._lyrics_pending = track
            return
        self._start_online_lyrics(track)

    def _start_online_lyrics(self, track: Track, *, force: bool = False) -> None:
        self._lyrics_pending = None
        worker = OnlineLyricsWorker(track, self, force=force)
        self._lyrics_search = worker
        worker.found.connect(self._on_online_lyrics_found)
        worker.missing.connect(self._on_online_lyrics_missing)
        worker.failed.connect(self._on_online_lyrics_failed)
        worker.finished.connect(self._on_online_lyrics_finished)
        worker.finished.connect(worker.deleteLater)
        if self._lyrics_window is not None and self._lyrics_window.isVisible():
            self._lyrics_window.set_searching(True)
            self._lyrics_window.set_status(tr("Buscando letra en internet…"))
        worker.start()

    def _on_lyrics_search_requested(self) -> None:
        track = self._player.current_track
        if track is None or not track.path or "://" in track.path:
            return
        worker = self._lyrics_options_worker
        if worker is not None and worker.isRunning():
            if self._lyrics_window is not None:
                self._lyrics_window.set_searching(True)
                self._lyrics_window.set_status(tr("Buscando letras en internet…"))
            return
        self._start_lyrics_options(track)

    def _start_lyrics_options(self, track: Track) -> None:
        worker = LyricsOptionsWorker(track, self)
        self._lyrics_options_worker = worker
        worker.options_ready.connect(self._on_lyrics_options_ready)
        worker.missing.connect(self._on_lyrics_options_missing)
        worker.failed.connect(self._on_lyrics_options_failed)
        worker.finished.connect(self._on_lyrics_options_finished)
        worker.finished.connect(worker.deleteLater)
        if self._lyrics_window is not None:
            self._lyrics_window.set_searching(True)
            self._lyrics_window.set_status(tr("Buscando letras en internet…"))
        worker.start()

    def _on_lyrics_options_ready(self, options: object) -> None:
        current = self._player.current_track
        if current is None:
            return
        if not isinstance(options, list) or not options:
            self._on_lyrics_options_missing(current.path)
            return
        if self._lyrics_window is not None:
            self._lyrics_window.set_searching(False)
            self._lyrics_window.show_candidates(options)

    def _on_lyrics_options_missing(self, track_path: str) -> None:
        current = self._player.current_track
        if current is None or current.path != track_path:
            return
        if self._lyrics_window is not None:
            self._lyrics_window.set_searching(False)
            self._lyrics_window.set_manual_search_available(True)
            self._lyrics_window.set_status(tr("No se encontraron letras para esta canción"))

    def _on_lyrics_options_failed(self, track_path: str) -> None:
        current = self._player.current_track
        if current is None or current.path != track_path:
            return
        if self._lyrics_window is not None:
            self._lyrics_window.set_searching(False)
            self._lyrics_window.set_manual_search_available(True)
            self._lyrics_window.set_status(
                tr("No se pudo conectar con el buscador de letras. Inténtalo de nuevo.")
            )

    def _on_lyrics_options_finished(self) -> None:
        self._lyrics_options_worker = None
        if self._lyrics_window is not None:
            self._lyrics_window.set_searching(False)

    def _on_lyrics_candidate_chosen(self, candidate: object) -> None:
        track = self._player.current_track
        if track is None or not track.path or "://" in track.path:
            return
        try:
            path = save_lyrics(track, candidate)  # type: ignore[arg-type]
        except OSError:
            try:
                path = save_lyrics(track, candidate, destination=shared_path(track))  # type: ignore[arg-type]
            except OSError as exc:  # noqa: BLE001 - la UI no debe romperse
                logger.warning("No se pudo guardar la letra elegida: %s", exc)
                self.statusBar().showMessage(
                    tr("No se pudo guardar la letra elegida"), ERROR_TIMEOUT_MS
                )
                return
        if self._lyrics_window is not None:
            self._lyrics_window.show_track(track)
        self.statusBar().showMessage(
            tr("Letra guardada en {path}").format(path=path), ERROR_TIMEOUT_MS
        )

    def _on_online_lyrics_found(self, track_path: str, lrc_path: str) -> None:
        current = self._player.current_track
        if current is None or current.path != track_path:
            return
        logger.info("Letra online guardada: %s", lrc_path)
        self.statusBar().showMessage(tr("Letra encontrada en internet"), ERROR_TIMEOUT_MS)
        if self._lyrics_window is not None and self._lyrics_window.isVisible():
            self._lyrics_window.show_track(current)

    def _on_online_lyrics_missing(self, track_path: str) -> None:
        current = self._player.current_track
        if current is None or current.path != track_path:
            return
        if self._lyrics_window is not None and self._lyrics_window.isVisible():
            self._lyrics_window.set_searching(False)
            self._lyrics_window.set_manual_search_available(True)
            self._lyrics_window.set_status(tr("No se encontró letra sincronizada en internet"))

    def _on_online_lyrics_failed(self, track_path: str) -> None:
        current = self._player.current_track
        if current is None or current.path != track_path:
            return
        if self._lyrics_window is not None and self._lyrics_window.isVisible():
            self._lyrics_window.set_searching(False)
            self._lyrics_window.set_manual_search_available(True)
            self._lyrics_window.set_status(
                tr("No se pudo conectar con el buscador de letras. Inténtalo de nuevo.")
            )

    def _on_online_lyrics_finished(self) -> None:
        self._lyrics_search = None
        if self._lyrics_window is not None and self._lyrics_window.isVisible():
            self._lyrics_window.set_searching(False)
        pending = self._lyrics_pending
        self._lyrics_pending = None
        current = self._player.current_track
        if pending is not None and current is not None and pending.path == current.path:
            self._ensure_online_lyrics(pending)

    def _on_show_lyrics(self) -> None:
        if self._lyrics_window is None:
            self._lyrics_window = LyricsWindow(self)
            self._lyrics_window.destroyed.connect(self._on_lyrics_destroyed)
            # Doble clic en una línea → saltar ahí y seguir reproduciendo.
            self._lyrics_window.seek_requested.connect(self._on_lyrics_seek)
            # Botón que aparece cuando la pista no tiene letra.
            self._lyrics_window.search_requested.connect(self._on_lyrics_search_requested)
            self._lyrics_window.manual_search_requested.connect(self._on_manual_lyrics_search)
            self._lyrics_window.refresh_requested.connect(self._sync_lyrics_position)
            self._lyrics_window.candidate_chosen.connect(self._on_lyrics_candidate_chosen)
            self._lyrics_window.play_requested.connect(self._on_play_clicked)
            self._lyrics_window.stop_requested.connect(self._on_media_stop)
        window = self._lyrics_window
        track = self._player.current_track
        window.show_track(track)
        if (
            track is not None
            and self._lyrics_search is not None
            and self._lyrics_search.isRunning()
            and self._lyrics_search.track_path == track.path
        ):
            window.set_searching(True)
            window.set_status(tr("Buscando letra en internet…"))
        window.show()
        window.raise_()
        window.activateWindow()
        # Justo al lado de la principal (el compositor puede ajustarlo).
        window.move(self.x() + self.width() + LYRICS_GAP_PX, self.y())

    def _on_lyrics_seek(self, position_ms: int) -> None:
        if self._player.current_track is None:
            return
        # Un salto desde la letra no debe dejar la barra bloqueada si quedó
        # marcada como "arrastrando" por una interacción anterior. Se bloquean
        # las señales para no aplicar un seek doble al soltar el deslizador.
        self._slider_seek.blockSignals(True)
        self._slider_seek.setSliderDown(False)
        self._slider_seek.setValue(position_ms)
        self._slider_seek.blockSignals(False)
        self._update_time_label(position_ms)
        if self._player.state == STATE_STOPPED:
            # Arranca y, en cuanto VLC tiene la pista, salta al punto pedido.
            self._player.play()
            QTimer.singleShot(150, lambda: self._player.seek(position_ms))
        else:
            self._player.seek(position_ms)
            if self._player.state == STATE_PAUSED:
                self._player.play()  # reanuda desde ese punto
        self.statusBar().showMessage(
            tr("▶ Saltado a {time} (letra)").format(time=format_time(position_ms)), ERROR_TIMEOUT_MS
        )

    def _on_lyrics_destroyed(self, *_args: Any) -> None:
        self._lyrics_window = None

    def _sync_lyrics_position(self) -> None:
        window = self._lyrics_window
        if window is None or not window.isVisible():
            return
        track = self._player.current_track
        if track is None or self._player.is_stream:
            return
        window.sync_position(self._player.position_ms())

    def _sync_playback_ui(self) -> None:
        # Sincroniza barra y letra directamente desde el reproductor. Sirve de
        # red de seguridad cuando position_changed no llega (p. ej. al saltar
        # desde la letra o al cambiar de escritorio).
        self._sync_seek_bar()
        self._sync_lyrics_position()

    def _sync_seek_bar(self) -> None:
        if self._player.state == STATE_STOPPED or self._slider_seek.isSliderDown():
            return
        position = self._player.position_ms()
        if position < 0:
            return
        if self._slider_seek.value() != position:
            self._slider_seek.setValue(position)
            self._update_time_label(position)

    def _on_manual_lyrics_search(self, title: str, artist: str) -> None:
        current = self._player.current_track
        if current is None or not current.path or "://" in current.path:
            return
        if self._lyrics_options_worker is not None and self._lyrics_options_worker.isRunning():
            if self._lyrics_window is not None:
                self._lyrics_window.set_status(tr("Espera a que termine la búsqueda actual…"))
            return
        manual = replace(
            current,
            title=title.strip() or current.title,
            artist=artist.strip() or current.artist,
            albumartist="",
        )
        if self._lyrics_window is not None:
            self._lyrics_window.set_manual_search_available(False)
        self._start_lyrics_options(manual)

    def _init_mpris(self) -> None:
        if sys.platform != "linux":
            return
        try:
            from app.core.mpris import MprisAdapter

            adapter = MprisAdapter(
                self._player,
                self._settings,
                on_raise=self._raise_requested.emit,
                on_quit=self._quit_requested.emit,
                on_shuffle_changed=self._shuffle_requested.emit,
                on_repeat_changed=self._repeat_requested.emit,
                on_next=self._mpris_next_requested.emit,
                on_previous=self._mpris_prev_requested.emit,
            )
            adapter.start()
            self._mpris = adapter
        except Exception as exc:  # noqa: BLE001 - la app funciona sin MPRIS
            logger.info("MPRIS deshabilitado: %s", exc)

    def _raise_and_activate(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    # -------------------------------------------------------------- helpers
    def _update_time_label(self, position_ms: int) -> None:
        if self._radio_view:
            # Un flujo de radio no tiene duración: símbolo de infinito.
            self._label_time.setText("∞ / ∞")
            return
        self._label_time.setText(
            f"{format_time(position_ms)} / {format_duration(self._duration_ms)}"
        )

    def _update_mute_icon(self, muted: bool) -> None:
        standard = (
            QStyle.StandardPixmap.SP_MediaVolumeMuted
            if muted
            else QStyle.StandardPixmap.SP_MediaVolume
        )
        self._icon_buttons[self._button_mute] = standard
        self._button_mute.setIcon(self._transport_icon(standard))

    # -------------------------------------------------------- persistencia
    def _resume_for(self, track: Track) -> dict[str, str | int] | None:
        resume = self._settings.last_playback
        if resume is None:
            return None
        if str(resume["path"]) != track.path:
            self._settings.last_playback = None
            return None
        position = int(resume["position_ms"])
        duration = track.duration_ms
        if position < RESUME_MIN_MS or (
            duration > 0 and position >= duration - RESUME_END_MARGIN_MS
        ):
            self._settings.last_playback = None
            return None
        return resume

    def _show_saved_position(self, position_ms: int) -> None:
        self._slider_seek.blockSignals(True)
        self._slider_seek.setValue(position_ms)
        self._slider_seek.blockSignals(False)
        self._update_time_label(position_ms)

    def _save_playback_state(self) -> None:
        state = self._player.state
        track = self._player.current_track
        if (
            state not in (STATE_PLAYING, STATE_PAUSED)
            or track is None
            or self._player.is_stream
            or not track.path
            or "://" in track.path
        ):
            self._settings.last_playback = None
            return
        position = self._player.position_ms()
        duration = self._player.duration_ms() or track.duration_ms
        if position < RESUME_MIN_MS or (
            duration > 0 and position >= duration - RESUME_END_MARGIN_MS
        ):
            self._settings.last_playback = None
            return
        self._settings.last_playback = {
            "path": track.path,
            "position_ms": position,
            "state": state,
        }

    def _restore_state(self) -> None:
        geometry = self._settings.window_geometry
        if geometry is not None:
            self.restoreGeometry(geometry)

        restored: list[Track] = []
        for path in self._settings.playlist_paths:
            if Path(path).is_file():
                restored.append(Track(path=path))
        if restored:
            self._player.playlist.add_many(restored)

        index = self._settings.playlist_index
        if 0 <= index < len(self._player.playlist):
            track = self._player.playlist.set_current(index)
            if track is not None:
                # Un solo archivo de metadatos al arranque: coste ms, no bloquea.
                try:
                    info = read_metadata(track.path)
                    track.title = info.title
                    track.artist = info.artist
                    track.album = info.album
                    track.duration_ms = info.duration_ms or track.duration_ms
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Metadatos de restauración omitidos: %s", exc)
                resume = self._resume_for(track)
                if self._settings.view_mode == VIEW_RADIO:
                    self._reset_header()
                else:
                    self._show_track(track)
                    if resume is not None:
                        position = int(resume["position_ms"])
                        self._player.set_resume_position(position, track.path)
                        self._show_saved_position(position)
                        if resume["state"] == STATE_PLAYING:
                            self._player.play_index(index)

        self._slider_volume.blockSignals(True)
        self._slider_volume.setValue(self._settings.volume)
        self._slider_volume.blockSignals(False)
        if self._settings.muted:
            self._button_mute.blockSignals(True)
            self._button_mute.setChecked(True)
            self._button_mute.blockSignals(False)
            self._update_mute_icon(True)

    def showEvent(self, event: object) -> None:  # noqa: N802
        # Al mostrarse (también si la ventana arranca maximizada)
        # hay que sincronizar: changeEvent aún no ha llegado.
        self._sync_fullscreen_layout()
        super().showEvent(event)  # type: ignore[arg-type]
        if not self._auto_scan_done:
            self._auto_scan_done = True
            if self._settings.auto_scan_on_start and self._settings.library_folders:
                # Se lanza tras el primer repintado: no debe frenar el arranque.
                QTimer.singleShot(250, self._auto_scan_saved_folders)

    def show_welcome_if_needed(self) -> None:
        if self._settings.welcome_shown:
            return
        self._settings.welcome_shown = True
        self._on_show_welcome()

    def _on_show_welcome(self) -> None:
        WelcomeDialog(self).exec()

    def _auto_scan_saved_folders(self) -> None:
        """Escaneo automático de las carpetas guardadas (al abrir la app).

        A diferencia de «Archivo → Escanear biblioteca» nunca abre el
        selector de carpetas: si no hay nada guardado no hace nada.
        """
        if self._scanner is not None and self._scanner.isRunning():
            return
        folders = [
            folder
            for folder in self._settings.library_folders
            if Path(folder).expanduser().is_dir()
        ]
        if not folders:
            return
        self._scan_queue = list(folders)
        self._start_next_scan()

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802
        if event.type() == QEvent.Type.WindowStateChange:
            self._sync_fullscreen_layout()
        super().changeEvent(event)

    def resizeEvent(self, event: object) -> None:  # noqa: N802
        super().resizeEvent(event)  # type: ignore[arg-type]

    def _is_big_window(self) -> bool:
        """¿Ventana grande? (maximizada o pantalla completa)."""
        return bool(self.isMaximized() or self.isFullScreen())

    def _apply_header_cap(self) -> None:
        """La cabecera conserva siempre su tamaño natural.

        Antes se estiraba al maximizar y el espectrograma se comía media
        pantalla; ahora la estética es idéntica en ventana normal y grande.
        """
        header = getattr(self, "_header_panel", None)
        if header is not None:
            header.setMaximumHeight(MAX_WIDGET_WIDTH)

    def _sync_fullscreen_layout(self) -> None:
        """Mantiene la estética original también a pantalla completa.

        No se agranda la cabecera, ni el espectro, ni se reparten los
        sobrantes: solo se actualiza el estado del menú Ver.
        """
        action = getattr(self, "_action_fullscreen", None)
        if action is not None:
            action.setChecked(self._is_big_window())
        top_row = getattr(self, "_top_row", None)
        if top_row is None:
            return
        self._central_layout.setStretch(self._header_index, 0)
        self._header_v.setStretch(self._top_row_index, 0)
        self._top_row.setStretch(self._spectrum_index, 0)
        item = top_row.itemAt(self._spectrum_index)
        if item is not None:
            item.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._spectrum.setMinimumWidth(SPECTRUM_WIDTH_PX)
        self._spectrum.setMaximumWidth(SPECTRUM_WIDTH_PX)
        self._spectrum.setFixedWidth(SPECTRUM_WIDTH_PX)
        self._spectrum.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self._apply_header_cap()
        self._central_layout.invalidate()
        self._header_v.invalidate()
        self._top_row.invalidate()

    def _on_toggle_fullscreen(self, checked: bool) -> None:
        """Alterna la ventana grande desde el menú Ver (Alt+F11).

        Maximiza (no pantalla completa): siguen visibles los botones de
        minimizar/maximizar/cerrar y la barra de tareas del escritorio.
        """
        if checked:
            self.showMaximized()
        else:
            self.showNormal()
        # changeEvent llega después; por si acaso el estado queda alineado ya.
        self._sync_fullscreen_layout()

    def closeEvent(self, event: object) -> None:
        if getattr(self, "_mpris_timer", None) is not None:
            self._mpris_timer.stop()
        if not self._factory_reset_pending and not self._uninstall_pending:
            self._save_playback_state()
            self._store_window_geometry()
            self._settings.playlist_paths = [track.path for track in self._player.playlist]
            self._settings.playlist_index = self._player.playlist.current_index

        if self._folder_loader is not None and self._folder_loader.isRunning():
            self._folder_loader.wait(5000)
        if self._scanner is not None and self._scanner.isRunning():
            self._scanner.cancel()
            self._scanner.wait(10000)
        if (
            self._lyrics_search is not None
            and self._lyrics_search.isRunning()
            and not self._lyrics_search.wait(8000)
        ):
            self._lyrics_search.terminate()
            self._lyrics_search.wait(1000)
        if self._lyrics_options_worker is not None and self._lyrics_options_worker.isRunning():
            self._lyrics_options_worker.wait(8000)
        if self._radio_song_search is not None and self._radio_song_search.isRunning():
            self._radio_song_search.wait(8000)
        if self._art_worker is not None and self._art_worker.isRunning():
            self._art_worker.wait(5000)
        for worker in list(self._download_workers):
            if worker.isRunning() and not worker.wait(15000):
                logger.warning("Descarga aún en curso al cerrar; se deja terminar el proceso")
        if self._lyrics_window is not None:
            self._lyrics_window.close()
        if self._now_playing_window is not None:
            self._now_playing_window.close()
        if self._mpris is not None:
            self._mpris.shutdown()
        self._spectrum.shutdown()
        if not self._factory_reset_pending:
            # En un restablecimiento la notificación debe sobrevivir al cierre.
            self._notifier.close_all()
        self._player.shutdown()
        self._library.close()
        if not self._factory_reset_pending and not self._uninstall_pending:
            self._compress_on_exit()
        logger.info("Ventana cerrada; estado guardado")
        super().closeEvent(event)  # type: ignore[arg-type]

    def _compress_on_exit(self) -> None:
        """Reductor de espacio en disco: comprime al salir (activo por defecto)."""
        if not self._settings.disk_saver:
            return
        try:
            freed = compress_app_data()
            freed += compress_project()
        except Exception as exc:  # noqa: BLE001 - el cierre no puede fallar
            logger.warning("Reductor de espacio: %s", exc)
            return
        if freed:
            logger.info("Reductor de espacio: %s liberados", human_size(freed))
