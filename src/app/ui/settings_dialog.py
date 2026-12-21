from __future__ import annotations

import logging
import platform
import sys
from pathlib import Path

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import Qt, QThread, Signal, qVersion
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.audio.outputs import list_audio_sinks
from app.core.dx1 import DX1_SUFFIX
from app.core.settings import (
    MAX_WINDOW_HEIGHT,
    MAX_WINDOW_WIDTH,
    MEDIA_SHORTCUT_DEFAULTS,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    SHORTCUT_DEFAULTS,
    Settings,
)
from app.i18n import LANGUAGES, tr
from app.themes import (
    DEFAULT_THEME_ID,
    Theme,
    create_custom_theme,
    delete_custom_theme,
    is_custom_theme,
    load_themes,
    rename_custom_theme,
    tabs_stylesheet,
)
from app.ui.install_dialog import InstallDialog
from app.utils.disk_saver import (
    compress_app_data,
    compress_project,
    dir_size,
    heavy_report,
    human_size,
    pending_archives,
    project_report,
    remove_heavy,
    restore_app_data,
    restore_project,
)
from app.utils.installer import is_frozen, is_installed_application, remove_installer
from app.utils.paths import COVERS_DIR, LYRICS_DIR

logger = logging.getLogger(__name__)

#: Valor centinela del combo de temas para «crear uno nuevo».
CREATE_THEME_SENTINEL = "__create_theme__"

#: Etiquetas (en español) de cada atajo personalizable, por ID.
SHORTCUT_LABELS: dict[str, str] = {
    "prev": "Pista anterior",
    "play_pause": "Reproducir/Pausar",
    "next": "Pista siguiente",
    "lyrics": "Ver letra",
    "view_canciones": "Ver: Canciones",
    "view_favoritos": "Ver: Favoritos",
    "view_radio": "Ver: Radio",
    "view_radio_favorites": "Ver: Radios (★)",
    "view_downloads": "Ver: Descargar canciones",
    "fullscreen": "Ventana grande",
    "open_files": "Abrir archivo(s)",
    "open_folder": "Abrir carpeta",
    "load_playlist": "Cargar playlist",
    "save_playlist": "Guardar playlist",
    "settings": "Ajustes",
    "quit": "Salir",
}

#: Etiquetas de los botones multimedia/Bluetooth, por ID.
MEDIA_SHORTCUT_LABELS: dict[str, str] = {
    "media_previous": "Botón anterior",
    "media_play_pause": "Botón reproducir/pausar",
    "media_play": "Botón reproducir",
    "media_pause": "Botón pausar",
    "media_stop": "Botón detener",
    "media_next": "Botón siguiente",
    "media_rewind": "Retroceder 10 segundos",
    "media_fast_forward": "Avanzar 10 segundos",
    "media_volume_down": "Bajar volumen",
    "media_volume_up": "Subir volumen",
    "media_mute": "Silenciar",
    "media_repeat": "Repetir",
    "media_shuffle": "Aleatorio",
}

#: Tamaño mínimo del diálogo.
DIALOG_MIN_SIZE = (620, 560)

#: Datos que se pueden eliminar desde Ajustes → Avanzado (id, etiqueta).
ERASE_OPTIONS: list[tuple[str, str]] = [
    ("songs", "Canciones (biblioteca)"),
    ("playlist", "Lista de reproducción"),
    ("favorites", "Favoritos"),
    ("radio", "Emisoras de radio"),
    ("searches", "Búsquedas guardadas"),
    ("played", "Historial de escuchadas"),
    ("downloads", "Historial de descargas"),
    ("playlists", "Listas guardadas (.m3u)"),
    ("lyrics", "Letras guardadas"),
    ("covers", "Carátulas descargadas"),
]


class DiskSaverWorker(QThread):
    """Comprime o restaura los .zip en segundo plano (pesan cientos de MB)."""

    done = Signal(int, int)  # bytes liberados, archivos restaurados

    def __init__(self, mode: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._mode = mode

    def run(self) -> None:  # noqa: D102 - hilo de trabajo
        freed = 0
        restored = 0
        try:
            if self._mode == "compress":
                freed = compress_app_data() + compress_project()
            elif self._mode == "purge":
                freed = remove_heavy()
            else:
                restored = len(restore_app_data()) + restore_project()
        except Exception as exc:  # noqa: BLE001 - el hilo no debe morir sin avisar
            logger.warning("Reductor de espacio: %s", exc)
        self.done.emit(freed, restored)


def _distribution_kind() -> str:
    if not is_frozen():
        return tr("Código fuente (Python)")
    if sys.platform.startswith("win"):
        return tr("Ejecutable de Windows (.exe)")
    if sys.platform == "darwin":
        return tr("Aplicación de macOS (.app)")
    return tr("AppImage de Linux")


class SettingsDialog(QDialog):

    apply_language = Signal(str)
    apply_settings = Signal(bool)
    apply_appearance = Signal(str, bool, bool, int)  # tema, espectro, carátula, zonas
    apply_window_size = Signal(int, int)
    apply_show_hidden = Signal(bool)
    apply_shortcuts = Signal(dict)
    apply_media_shortcuts = Signal(dict)
    apply_audio_device = Signal(str)
    test_notification = Signal()
    factory_reset = Signal()
    erase_data = Signal(list)  # ids seleccionados en «Eliminar datos»
    erase_main_data = Signal()  # botón rojo: radio + favoritos + canciones
    export_dx1_requested = Signal(str)  # ruta elegida para exportar (.dx1)
    import_dx1_requested = Signal(str)  # ruta elegida para importar (.dx1)
    uninstall_requested = Signal()

    def __init__(
        self,
        settings: Settings,
        notifier_backend: str,
        version: str,
        library_stats: dict[str, int] | None = None,
        parent: QWidget | None = None,
        theme: Theme | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Ajustes de PyAmp"))
        self.setModal(True)
        self.setMinimumSize(*DIALOG_MIN_SIZE)
        self._settings = settings
        self._media_shortcuts = settings.media_shortcuts
        self._disk_worker: DiskSaverWorker | None = None

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        if theme is not None:
            tabs.setStyleSheet(tabs_stylesheet(theme))
        layout.addWidget(tabs)

        tabs.addTab(
            self._build_general(settings, notifier_backend, version, library_stats), tr("General")
        )
        tabs.addTab(self._build_appearance(settings), tr("Apariencia"))
        tabs.addTab(self._build_shortcuts(settings), tr("Atajos"))
        tabs.addTab(self._build_advanced(), tr("Avanzado"))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accepted)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ------------------------------------------------------------- pestañas
    def _build_general(
        self,
        settings: Settings,
        notifier_backend: str,
        version: str,
        library_stats: dict[str, int] | None,
    ) -> QWidget:
        content = QWidget()
        outer = QVBoxLayout(content)
        outer.setSpacing(10)

        language_group = QGroupBox(tr("Idioma"))
        language_form = QFormLayout(language_group)
        self._combo_language = QComboBox()
        for code, name in LANGUAGES.items():
            self._combo_language.addItem(name, code)
        language_index = self._combo_language.findData(settings.language)
        self._combo_language.setCurrentIndex(language_index if language_index >= 0 else 0)
        self._combo_language.setToolTip(
            tr("Idioma de la aplicación. Al aceptar, PyAmp se reinicia en el idioma elegido.")
        )
        language_form.addRow(tr("Idioma:"), self._combo_language)
        outer.addWidget(language_group)

        notif_group = QGroupBox(tr("Notificaciones"))
        notif_form = QFormLayout(notif_group)
        self._check_enabled = QCheckBox(tr("Activar notificaciones de escritorio"))
        self._check_enabled.setChecked(settings.notifications_enabled)
        notif_form.addRow(self._check_enabled)

        self._button_test = QPushButton(tr("Probar notificación"))
        self._button_test.setToolTip(tr("Envía una notificación de prueba ahora"))
        self._button_test.clicked.connect(self.test_notification.emit)
        notif_form.addRow(self._button_test)
        outer.addWidget(notif_group)

        audio_group = QGroupBox(tr("Audio"))
        audio_form = QFormLayout(audio_group)
        audio_row = QWidget()
        audio_layout = QHBoxLayout(audio_row)
        audio_layout.setContentsMargins(0, 0, 0, 0)
        self._combo_audio_device = QComboBox()
        self._combo_audio_device.setMinimumContentsLength(28)
        self._combo_audio_device.setToolTip(
            tr(
                "Salida donde suena PyAmp. En automático se usan los cascos "
                "Bluetooth si están conectados; si no, la salida del sistema."
            )
        )
        self._button_refresh_audio = QPushButton(tr("Actualizar"))
        self._button_refresh_audio.setToolTip(
            tr("Buscar de nuevo altavoces y auriculares conectados")
        )
        self._button_refresh_audio.clicked.connect(
            lambda: self._load_audio_devices(str(self._combo_audio_device.currentData() or ""))
        )
        audio_layout.addWidget(self._combo_audio_device, stretch=1)
        audio_layout.addWidget(self._button_refresh_audio)
        audio_form.addRow(tr("Salida de audio:"), audio_row)
        self._load_audio_devices(settings.audio_device)
        outer.addWidget(audio_group)

        scan_group = QGroupBox(tr("Biblioteca"))
        scan_form = QFormLayout(scan_group)
        self._check_autoscan = QCheckBox(tr("Escanear las carpetas guardadas al abrir PyAmp"))
        self._check_autoscan.setToolTip(
            tr("Actualiza la biblioteca automáticamente en cada inicio de PyAmp.")
        )
        self._check_autoscan.setChecked(settings.auto_scan_on_start)
        scan_form.addRow(self._check_autoscan)
        outer.addWidget(scan_group)

        dx1_group = QGroupBox(tr("Configuración (.json)"))
        dx1_form = QFormLayout(dx1_group)
        dx1_help = QLabel(
            tr("Archivo JSON legible: guarda todo lo transportable para llevarlo " "a otro equipo.")
        )
        dx1_help.setWordWrap(True)
        dx1_form.addRow(dx1_help)
        dx1_row = QWidget()
        dx1_layout = QHBoxLayout(dx1_row)
        dx1_layout.setContentsMargins(0, 0, 0, 0)
        self._button_export_dx1 = QPushButton(tr("Exportar…"))
        self._button_export_dx1.setToolTip(tr("Guarda la configuración en un archivo .json"))
        self._button_export_dx1.clicked.connect(self._on_export_dx1)
        self._button_import_dx1 = QPushButton(tr("Importar…"))
        self._button_import_dx1.setToolTip(tr("Restaura la configuración desde un archivo .json"))
        self._button_import_dx1.clicked.connect(self._on_import_dx1)
        dx1_layout.addWidget(self._button_export_dx1)
        dx1_layout.addWidget(self._button_import_dx1)
        dx1_layout.addStretch(1)
        dx1_form.addRow(dx1_row)
        outer.addWidget(dx1_group)

        info_group = QGroupBox(tr("Información"))
        info_form = QFormLayout(info_group)
        info_form.addRow(tr("Versión:"), QLabel(version))
        info_form.addRow(tr("Autor:"), QLabel("Danix13-glich"))
        info_form.addRow(
            tr("Sistema:"),
            QLabel(f"{platform.system()} {platform.release()} ({platform.machine()})"),
        )
        info_form.addRow(tr("Python:"), QLabel(platform.python_version()))
        info_form.addRow(tr("Qt:"), QLabel(f"PySide6 {pyside_version} (Qt {qVersion()})"))
        info_form.addRow(tr("Formato:"), QLabel(_distribution_kind()))
        info_form.addRow(tr("Notificador:"), QLabel(notifier_backend))
        if library_stats is not None:
            info_form.addRow(
                tr("Biblioteca:"),
                QLabel(
                    tr("{tracks} pistas · {artists} artistas · {albums} álbumes").format(
                        tracks=library_stats.get("tracks", 0),
                        artists=library_stats.get("artists", 0),
                        albums=library_stats.get("albums", 0),
                    )
                ),
            )

        install_box = QWidget()
        self._install_box = install_box
        install_layout = QVBoxLayout(install_box)
        install_layout.setContentsMargins(0, 6, 0, 0)
        install_layout.setSpacing(4)
        self._button_install = QPushButton(tr("Instalar"))
        self._button_install.setToolTip(tr("Instala PyAmp en este equipo"))
        self._button_install.clicked.connect(self._on_install)
        install_layout.addWidget(self._button_install)
        installed = is_installed_application()
        if installed:
            # Ya se ejecuta desde la copia instalada: no hay nada que instalar.
            self._hide_install()
        info_form.addRow(install_box)

        uninstall_box = QWidget()
        self._uninstall_box = uninstall_box
        uninstall_layout = QVBoxLayout(uninstall_box)
        uninstall_layout.setContentsMargins(0, 0, 0, 0)
        uninstall_layout.setSpacing(4)
        self._button_uninstall = QPushButton(tr("Desinstalar PyAmp"))
        self._button_uninstall.setToolTip(tr("Desinstala PyAmp y sus datos de este equipo"))
        self._button_uninstall.clicked.connect(self._on_uninstall)
        uninstall_layout.addWidget(self._button_uninstall)
        if not installed:
            self._uninstall_box.hide()
            self._button_uninstall.hide()
        info_form.addRow(uninstall_box)
        outer.addWidget(info_group)

        credits_group = QGroupBox(tr("Programas y código incluido"))
        credits_layout = QVBoxLayout(credits_group)
        credits = QLabel(
            tr(
                "FFmpeg: descarga y convierte el audio a MP3. Se incluye como binario "
                "mediante imageio-ffmpeg; no se ha modificado su código.\n"
                "yt-dlp: obtiene el audio de las búsquedas. Sin modificaciones.\n"
                "PySide6/Qt, Mutagen, Pillow, dbus-next y requests: bibliotecas que "
                "usa PyAmp.\n"
                "Los iconos de las emisoras pertenecen a sus respectivas emisoras."
            )
        )
        credits.setWordWrap(True)
        credits.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        credits_layout.addWidget(credits)
        outer.addWidget(credits_group)
        outer.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        return scroll

    def _load_audio_devices(self, selected: str = "") -> None:
        combo = self._combo_audio_device
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(tr("Automática (Bluetooth si está conectado)"), "")
        seen = {""}
        for sink in list_audio_sinks():
            combo.addItem(sink.label, sink.name)
            seen.add(sink.name)
        if selected and selected not in seen:
            combo.addItem(tr("No disponible: {name}").format(name=selected), selected)
        index = combo.findData(selected)
        combo.setCurrentIndex(index if index >= 0 else 0)
        combo.blockSignals(False)

    def _build_appearance(self, settings: Settings) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)

        themes = load_themes()
        self._themes = themes

        # Selector, nombre y borrado en la misma línea, a la derecha del tema.
        self._combo_theme = QComboBox()
        for theme in themes.values():
            self._combo_theme.addItem(theme.name, theme.id)
        self._combo_theme.addItem(tr("Crear tema nuevo…"), CREATE_THEME_SENTINEL)
        wanted = settings.theme_id or DEFAULT_THEME_ID
        index = self._combo_theme.findData(wanted)
        self._combo_theme.setCurrentIndex(index if index >= 0 else 0)
        self._combo_theme.setToolTip(tr("Tema visual de toda la aplicación"))
        self._combo_theme.currentIndexChanged.connect(self._on_theme_changed)

        self._edit_current_name = QLineEdit()
        self._edit_current_name.setMaximumWidth(180)
        self._edit_current_name.setPlaceholderText(tr("Nombre del tema actual"))
        self._edit_current_name.setToolTip(tr("Solo se pueden renombrar los temas personalizados"))
        self._btn_delete_theme = QPushButton(tr("Eliminar"))
        self._btn_delete_theme.setToolTip(tr("Eliminar tema"))
        self._btn_delete_theme.clicked.connect(self._on_delete_theme)

        theme_row = QWidget()
        theme_layout = QHBoxLayout(theme_row)
        theme_layout.setContentsMargins(0, 0, 0, 0)
        theme_layout.addWidget(self._combo_theme, stretch=1)
        theme_layout.addWidget(self._edit_current_name)
        theme_layout.addWidget(self._btn_delete_theme)
        form.addRow(tr("Tema:"), theme_row)

        self._color_values: dict[str, str] = {
            "bg": "#17171b",
            "text": "#e8e8ee",
            "accent": "#3d7bd9",
        }
        self._create_group = QGroupBox(tr("Crear tema nuevo"))
        create_form = QFormLayout(self._create_group)
        self._edit_theme_name = QLineEdit()
        self._edit_theme_name.setPlaceholderText(tr("Mi tema"))
        self._edit_theme_name.setToolTip(tr("Nombre para el nuevo tema"))
        create_form.addRow(tr("Nombre del tema:"), self._edit_theme_name)
        self._btn_color_bg = self._make_color_button("bg", "Fondo")
        self._btn_color_text = self._make_color_button("text", "Texto")
        self._btn_color_accent = self._make_color_button("accent", "Color de acento")
        create_form.addRow(tr("Fondo:"), self._btn_color_bg)
        create_form.addRow(tr("Texto:"), self._btn_color_text)
        create_form.addRow(tr("Acento:"), self._btn_color_accent)
        self._create_group.setVisible(False)
        form.addRow(self._create_group)

        size_row = QHBoxLayout()
        self._spin_width = QSpinBox()
        self._spin_width.setRange(MIN_WINDOW_WIDTH, MAX_WINDOW_WIDTH)
        self._spin_width.setSuffix(" px")
        self._spin_width.setValue(settings.window_width)
        self._spin_height = QSpinBox()
        self._spin_height.setRange(MIN_WINDOW_HEIGHT, MAX_WINDOW_HEIGHT)
        self._spin_height.setSuffix(" px")
        self._spin_height.setValue(settings.window_height)
        size_row.addWidget(QLabel(tr("Ancho")))
        size_row.addWidget(self._spin_width)
        size_row.addWidget(QLabel(tr("Alto")))
        size_row.addWidget(self._spin_height)
        size_row.addStretch(1)
        size_widget = QWidget()
        size_widget.setLayout(size_row)
        self._spin_width.setToolTip(tr("Tamaño por defecto de la ventana principal"))
        form.addRow(tr("Tamaño de la ventana:"), size_widget)

        self._check_spectrum = QCheckBox(tr("Mostrar espectrograma en la cabecera"))
        self._check_spectrum.setChecked(settings.show_spectrum)
        form.addRow(self._check_spectrum)

        self._combo_spectrum_zones = QComboBox()
        self._combo_spectrum_zones.addItem(tr("2 zonas (actual)"), 2)
        self._combo_spectrum_zones.addItem(tr("1 zona"), 1)
        zones_index = self._combo_spectrum_zones.findData(settings.spectrum_zones)
        self._combo_spectrum_zones.setCurrentIndex(zones_index if zones_index >= 0 else 0)
        self._combo_spectrum_zones.setToolTip(tr("Forma del espectrograma: dos zonas o una sola"))
        form.addRow(tr("Tipo de espectrograma:"), self._combo_spectrum_zones)
        self._combo_spectrum_zones.setEnabled(settings.show_spectrum)
        self._check_spectrum.toggled.connect(self._combo_spectrum_zones.setEnabled)

        self._check_cover = QCheckBox(tr("Mostrar imagen en la cabecera"))
        self._check_cover.setChecked(settings.show_cover)
        form.addRow(self._check_cover)

        self._check_hidden = QCheckBox(tr("Mostrar archivos ocultos"))
        self._check_hidden.setChecked(settings.show_hidden)
        self._check_hidden.setToolTip(
            tr("Los archivos ocultos aparecen al principio, con un «-» delante.")
        )
        form.addRow(self._check_hidden)
        self._on_theme_changed()
        return page

    def _make_color_button(self, role: str, label: str) -> QPushButton:
        button = QPushButton()
        button.setMinimumWidth(120)
        button.setToolTip(label)
        button.clicked.connect(lambda: self._pick_color(role))
        self._apply_color_style(button, self._color_values[role])
        return button

    def _apply_color_style(self, button: QPushButton, color: str) -> None:
        text = "#000000" if QColor(color).lightness() > 140 else "#ffffff"
        button.setText(color.upper())
        button.setStyleSheet(
            f"QPushButton {{ background-color: {color}; color: {text};"
            " border: 1px solid #808080; border-radius: 4px; padding: 4px 12px; }"
        )

    def _pick_color(self, role: str) -> None:
        current = QColor(self._color_values[role])
        chosen = QColorDialog.getColor(current, self, tr("Elegir color"))
        if not chosen.isValid():
            return
        self._color_values[role] = chosen.name()
        button = {
            "bg": self._btn_color_bg,
            "text": self._btn_color_text,
            "accent": self._btn_color_accent,
        }[role]
        self._apply_color_style(button, chosen.name())

    def _on_theme_changed(self) -> None:
        selected = str(self._combo_theme.currentData() or "")
        creating = selected == CREATE_THEME_SENTINEL
        custom = not creating and is_custom_theme(selected)
        self._create_group.setVisible(creating)
        self._edit_current_name.setEnabled(custom)
        self._btn_delete_theme.setEnabled(custom)
        theme = self._themes.get(selected) if custom else None
        self._edit_current_name.setText(theme.name if theme is not None else "")

    def _on_delete_theme(self) -> None:
        theme_id = str(self._combo_theme.currentData() or "")
        theme = self._themes.get(theme_id)
        if theme is None or not is_custom_theme(theme_id):
            return
        answer = QMessageBox.question(
            self,
            tr("Eliminar tema"),
            tr("¿Eliminar el tema «{name}»?").format(name=theme.name),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if not delete_custom_theme(theme_id):
            return
        index = self._combo_theme.findData(theme_id)
        if index >= 0:
            self._combo_theme.removeItem(index)
        self._themes = load_themes()
        default_index = self._combo_theme.findData(DEFAULT_THEME_ID)
        self._combo_theme.setCurrentIndex(default_index if default_index >= 0 else 0)
        self._on_theme_changed()

    def _build_advanced(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(12)

        media_group = QGroupBox(tr("Botones multimedia y Bluetooth"))
        media_layout = QVBoxLayout(media_group)
        media_hint = QLabel(
            tr(
                "PyAmp acepta los botones multimedia habituales de auriculares y "
                "dispositivos Bluetooth (reproducir, pausar, siguiente, volumen, "
                "etc.). Aquí puedes cambiar qué hace cada botón o asignarle una "
                "combinación de teclas. Deja una casilla vacía para desactivar "
                "ese botón. La asignación se aplica a todos los dispositivos."
            )
        )
        media_hint.setWordWrap(True)
        media_layout.addWidget(media_hint)

        self._media_shortcut_edits: dict[str, QKeySequenceEdit] = {}
        items = list(MEDIA_SHORTCUT_DEFAULTS.items())
        half = (len(items) + 1) // 2
        columns = QHBoxLayout()
        columns.setSpacing(24)
        custom = self._media_shortcuts
        for chunk in (items[:half], items[half:]):
            form = QFormLayout()
            form.setVerticalSpacing(6)
            form.setHorizontalSpacing(12)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            for shortcut_id, default in chunk:
                label_text = tr(MEDIA_SHORTCUT_LABELS[shortcut_id])
                label = QLabel(label_text)
                edit = QKeySequenceEdit(QKeySequence(custom.get(shortcut_id, default)))
                edit.setAccessibleName(label_text)
                edit.setToolTip(
                    tr("Pulsa el botón del dispositivo o la combinación que quieras usar.")
                )
                self._media_shortcut_edits[shortcut_id] = edit
                form.addRow(label, edit)
            columns.addLayout(form)
        columns.addStretch(1)
        media_layout.addLayout(columns)

        self._button_reset_media = QPushButton(tr("Restaurar botones multimedia"))
        self._button_reset_media.clicked.connect(self._reset_media_shortcuts)
        media_layout.addWidget(self._button_reset_media, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(media_group)

        layout.addWidget(self._build_disk_saver())
        layout.addWidget(self._build_erase_data())

        access_group = QGroupBox(tr("Acceso a carpetas"))
        access_layout = QVBoxLayout(access_group)
        self._check_access_all = QCheckBox(tr("Acceso a todos los lugares (Linux)"))
        self._check_access_all.setToolTip(
            tr(
                "Permite abrir carpetas fuera de tu carpeta personal, como /home/ "
                "(las carpetas de otros usuarios) o discos del sistema. No hace "
                "falta para {home} ni sus subcarpetas."
            ).format(home=Path.home())
        )
        self._check_access_all.setChecked(self._settings.access_all_places)
        access_layout.addWidget(self._check_access_all)
        layout.addWidget(access_group)

        reset_group = QGroupBox(tr("Restaurar valores de fábrica"))
        reset_layout = QVBoxLayout(reset_group)
        hint = QLabel(
            tr(
                "Borra la biblioteca de canciones, los favoritos, las listas, las "
                "emisoras de radio, los temas personalizados y todos los ajustes, "
                "incluido el idioma.\n"
                "Tus archivos de música no se borran."
            )
        )
        hint.setWordWrap(True)
        reset_layout.addWidget(hint)
        self._button_factory_reset = QPushButton(tr("Restaurar valores de fábrica"))
        self._button_factory_reset.clicked.connect(self._on_factory_reset)
        reset_layout.addWidget(self._button_factory_reset, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(reset_group)
        layout.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll)
        return page

    # ------------------------------------------------- reductor de espacio
    def _build_disk_saver(self) -> QGroupBox:
        group = QGroupBox(tr("Reductor de espacio en disco"))
        layout = QVBoxLayout(group)
        hint = QLabel(
            tr(
                "Comprime en .zip las cachés de desarrollo y los datos de PyAmp que "
                "solo hacen falta mientras suena (carátulas y letras): al abrir la "
                "app lo necesario se descomprime y, al cerrar, se vuelve a comprimir. "
                "Las carpetas build y dist no se comprimen (son binarios ya "
                "comprimidos): se pueden eliminar porque se regeneran al compilar."
            )
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        warning = QLabel(
            tr(
                "Hace que ocupe menos espacio en disco, si, pero acorta muy poco "
                "la vida del disco."
            )
        )
        warning.setWordWrap(True)
        warning.setStyleSheet("font-style: italic;")
        layout.addWidget(warning)

        self._check_disk_saver = QCheckBox(tr("Reductor de espacio en disco"))
        self._check_disk_saver.setChecked(self._settings.disk_saver)
        self._check_disk_saver.setToolTip(
            tr("Activo por defecto: los .zip se preparan al salir de PyAmp.")
        )
        self._check_disk_saver.toggled.connect(self._on_disk_saver_toggled)
        layout.addWidget(self._check_disk_saver)

        self._label_saver_info = QLabel(self._saver_info_text())
        self._label_saver_info.setWordWrap(True)
        self._label_saver_info.setProperty("muted", True)
        layout.addWidget(self._label_saver_info)

        buttons = QHBoxLayout()
        self._button_saver_compress = QPushButton(tr("Comprimir ahora"))
        self._button_saver_compress.clicked.connect(lambda: self._run_disk_saver("compress"))
        buttons.addWidget(self._button_saver_compress)
        self._button_saver_restore = QPushButton(tr("Restaurar archivos comprimidos"))
        self._button_saver_restore.clicked.connect(lambda: self._run_disk_saver("restore"))
        buttons.addWidget(self._button_saver_restore)
        self._button_saver_purge = QPushButton(tr("Eliminar build y dist"))
        self._button_saver_purge.setToolTip(tr("Se regeneran la próxima vez que compiles PyAmp."))
        self._button_saver_purge.clicked.connect(self._on_purge_heavy)
        buttons.addWidget(self._button_saver_purge)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self._label_saver_status = QLabel("")
        self._label_saver_status.setWordWrap(True)
        layout.addWidget(self._label_saver_status)
        return group

    def _saver_info_text(self) -> str:
        parts: list[str] = []
        report = project_report()
        if report:
            names = ", ".join(name for name, _size in report)
            total = sum(size for _name, size in report)
            parts.append(
                tr("Cachés de desarrollo: {names} ({size})").format(
                    names=names, size=human_size(total)
                )
            )
        heavy = heavy_report()
        if heavy:
            names = ", ".join(name for name, _size in heavy)
            total = sum(size for _name, size in heavy)
            parts.append(
                tr("Compilación: {names} ({size}) — se pueden eliminar").format(
                    names=names, size=human_size(total)
                )
            )
        pending = pending_archives()
        if pending:
            parts.append(tr("Ya comprimido: {names}").format(names=", ".join(pending)))
        app_size = dir_size(COVERS_DIR) + dir_size(LYRICS_DIR)
        if app_size:
            parts.append(tr("Carátulas y letras: {size}").format(size=human_size(app_size)))
        return "\n".join(parts) or tr("No hay nada grande que comprimir todavía.")

    def _on_disk_saver_toggled(self, checked: bool) -> None:
        self._settings.disk_saver = checked

    def _on_purge_heavy(self) -> None:
        heavy = heavy_report()
        if not heavy:
            self._label_saver_status.setText(tr("No hay carpetas de compilación"))
            return
        total = sum(size for _name, size in heavy)
        answer = QMessageBox.warning(
            self,
            tr("Eliminar build y dist"),
            tr(
                "¿Eliminar las carpetas build y dist?\n\n"
                "Se regeneran al compilar PyAmp. Ahorrarás {size}."
            ).format(size=human_size(total)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._run_disk_saver("purge")

    def _run_disk_saver(self, mode: str) -> None:
        if self._disk_worker is not None and self._disk_worker.isRunning():
            return
        self._button_saver_compress.setEnabled(False)
        self._button_saver_restore.setEnabled(False)
        self._button_saver_purge.setEnabled(False)
        if mode == "compress":
            status = tr("Comprimiendo…")
        elif mode == "purge":
            status = tr("Eliminando…")
        else:
            status = tr("Restaurando…")
        self._label_saver_status.setText(status)
        worker = DiskSaverWorker(mode, self)
        worker.done.connect(self._on_disk_worker_done)
        self._disk_worker = worker
        worker.start()

    def _on_disk_worker_done(self, freed: int, restored: int) -> None:
        self._button_saver_compress.setEnabled(True)
        self._button_saver_restore.setEnabled(True)
        self._button_saver_purge.setEnabled(True)
        if freed:
            message = tr("Liberados {size}").format(size=human_size(freed))
        elif restored:
            message = tr("Restaurados {count} archivos").format(count=restored)
        else:
            message = tr("No había nada que hacer")
        self._label_saver_status.setText(message)
        self._label_saver_info.setText(self._saver_info_text())

    # ----------------------------------------------------- eliminar datos
    def _build_erase_data(self) -> QGroupBox:
        group = QGroupBox(tr("Eliminar datos"))
        layout = QVBoxLayout(group)
        hint = QLabel(
            tr(
                "Marca lo que quieras borrar y pulsa el botón. "
                "Tus archivos de música no se borran."
            )
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        self._erase_checks: dict[str, QCheckBox] = {}
        for index, (key, label) in enumerate(ERASE_OPTIONS):
            box = QCheckBox(tr(label))
            self._erase_checks[key] = box
            grid.addWidget(box, index // 2, index % 2)
        layout.addLayout(grid)

        buttons = QHBoxLayout()
        self._button_erase_selected = QPushButton(tr("Eliminar lo seleccionado"))
        self._button_erase_selected.clicked.connect(self._on_erase_selected)
        buttons.addWidget(self._button_erase_selected)
        self._button_erase_main = QPushButton(tr("Eliminar todo"))
        self._button_erase_main.setStyleSheet(
            "QPushButton { background-color: #b3261e; color: #ffffff;"
            " border-radius: 4px; }"
            " QPushButton:hover { background-color: #d93025; }"
            " QPushButton:pressed { background-color: #8c1d17; }"
        )
        self._button_erase_main.setToolTip(
            tr("Borra de golpe los tres datos principales de PyAmp.")
        )
        self._button_erase_main.clicked.connect(self._on_erase_main)
        buttons.addWidget(self._button_erase_main)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        return group

    def _on_erase_selected(self) -> None:
        selected = [key for key, box in self._erase_checks.items() if box.isChecked()]
        if not selected:
            QMessageBox.information(
                self,
                tr("Eliminar datos"),
                tr("Marca al menos una casilla para borrar algo."),
            )
            return
        labels = dict(ERASE_OPTIONS)
        names = ", ".join(tr(labels[key]) for key in selected)
        answer = QMessageBox.warning(
            self,
            tr("Eliminar datos"),
            tr("¿Eliminar {items}?\n\nEsta acción no se puede deshacer.").format(items=names),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        for box in self._erase_checks.values():
            box.setChecked(False)
        self.erase_data.emit(selected)

    def _on_erase_main(self) -> None:
        answer = QMessageBox.warning(
            self,
            tr("Eliminar datos"),
            tr(
                "¿Eliminar las emisoras de radio, los favoritos y las canciones "
                "de la biblioteca?\n\nEsta acción no se puede deshacer."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.erase_main_data.emit()

    def _reset_media_shortcuts(self) -> None:
        for shortcut_id, edit in self._media_shortcut_edits.items():
            edit.setKeySequence(QKeySequence(MEDIA_SHORTCUT_DEFAULTS[shortcut_id]))

    def _on_factory_reset(self) -> None:
        answer = QMessageBox.warning(
            self,
            tr("Restaurar valores de fábrica"),
            tr(
                "¿Restaurar PyAmp a sus valores de fábrica?\n\n"
                "Se eliminarán la biblioteca de canciones, los favoritos, las listas, "
                "las emisoras de radio, los temas personalizados y todos los ajustes, "
                "incluido el idioma.\n"
                "Tus archivos de música no se borran.\n\n"
                "La app se cerrará y recibirás una notificación para abrirla de nuevo."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.accept()
        self.factory_reset.emit()

    # ------------------------------------------------------------ instalación
    def _hide_install(self) -> None:
        self._button_install.hide()
        self._install_box.hide()

    def _show_uninstall(self) -> None:
        self._uninstall_box.show()
        self._button_uninstall.show()

    def _on_install(self) -> None:
        self._button_install.setEnabled(False)
        dialog = InstallDialog(self)
        dialog.start()
        dialog.exec()
        self._button_install.setEnabled(True)

        if dialog.error:
            QMessageBox.warning(
                self,
                tr("Instalación de PyAmp"),
                tr("No se pudo instalar: {error}").format(error=dialog.error),
            )
            return
        installed = dialog.install_result
        if installed is None:
            return
        self._hide_install()
        self._show_uninstall()
        if not (installed.installer_removable and installed.installer_path):
            QMessageBox.information(self, tr("Instalación completada"), installed.message)
            return
        answer = QMessageBox.question(
            self,
            tr("Instalación completada"),
            tr("¿Quieres eliminar el archivo instalador?\n{path}").format(
                path=installed.installer_path
            ),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if not remove_installer(installed.installer_path):
            QMessageBox.warning(
                self,
                tr("Instalación de PyAmp"),
                tr("No se pudo eliminar el archivo instalador."),
            )

    def _on_uninstall(self) -> None:
        answer = QMessageBox.warning(
            self,
            tr("Desinstalar PyAmp"),
            tr(
                "¿Desinstalar PyAmp de este equipo?\n\n"
                "Se eliminarán la aplicación instalada, la configuración, la "
                "biblioteca, las carátulas, las letras, las descargas guardadas "
                "por PyAmp y el runtime.\n"
                "Tus archivos de música no se borran.\n\n"
                "PyAmp se cerrará para completar la desinstalación."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.accept()
        self.uninstall_requested.emit()

    def _build_shortcuts(self, settings: Settings) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        hint = QLabel(tr("Pulsa la combinación nueva en cada recuadro. Vacío = valor por defecto."))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        note = QLabel(
            tr(
                "Si el PC no tiene las teclas ya definidas en su configuracion, "
                "aqui solo funcionara si esta en la app en ese momento."
            )
        )
        note.setWordWrap(True)
        note.setStyleSheet("font-style: italic;")
        layout.addWidget(note)

        custom = settings.shortcuts
        self._shortcut_edits: dict[str, QKeySequenceEdit] = {}
        items = list(SHORTCUT_DEFAULTS.items())
        half = (len(items) + 1) // 2
        columns = QHBoxLayout()
        columns.setSpacing(24)
        for chunk in (items[:half], items[half:]):
            form = QFormLayout()
            form.setVerticalSpacing(6)
            form.setHorizontalSpacing(12)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            for shortcut_id, default in chunk:
                label_text = tr(SHORTCUT_LABELS[shortcut_id])
                label = QLabel(f"{label_text} ({default}):")
                edit = QKeySequenceEdit(QKeySequence(custom.get(shortcut_id, default)))
                edit.setAccessibleName(label_text)
                self._shortcut_edits[shortcut_id] = edit
                form.addRow(label, edit)
            columns.addLayout(form)
        columns.addStretch(1)
        layout.addLayout(columns)
        layout.addStretch(1)
        return page

    # --------------------------------------------------------------- señales
    # ------------------------------------------------------------- .dx1
    def _on_export_dx1(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Exportar configuración"),
            str(Path.home() / f"pyamp-configuracion{DX1_SUFFIX}"),
            f"{tr('Configuración PyAmp')} (*{DX1_SUFFIX})",
        )
        if path:
            self.export_dx1_requested.emit(path)

    def _on_import_dx1(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Importar configuración"),
            str(Path.home()),
            f"{tr('Configuración PyAmp')} (*{DX1_SUFFIX})",
        )
        if path:
            self.import_dx1_requested.emit(path)

    def _on_accepted(self) -> None:
        self.apply_language.emit(str(self._combo_language.currentData() or "es"))
        self.apply_settings.emit(self._check_enabled.isChecked())
        selected = str(self._combo_theme.currentData() or DEFAULT_THEME_ID)
        if selected != CREATE_THEME_SENTINEL and is_custom_theme(selected):
            new_name = self._edit_current_name.text().strip()
            if new_name:
                rename_custom_theme(selected, new_name)
        self.apply_appearance.emit(
            self._resolve_theme_id(),
            self._check_spectrum.isChecked(),
            self._check_cover.isChecked(),
            int(self._combo_spectrum_zones.currentData() or 2),
        )
        self.apply_window_size.emit(self._spin_width.value(), self._spin_height.value())
        self.apply_show_hidden.emit(self._check_hidden.isChecked())
        self.apply_shortcuts.emit(self._collect_shortcuts())
        self.apply_media_shortcuts.emit(self._collect_media_shortcuts())
        self.apply_audio_device.emit(str(self._combo_audio_device.currentData() or ""))
        self._settings.auto_scan_on_start = self._check_autoscan.isChecked()
        self._settings.access_all_places = self._check_access_all.isChecked()
        self.accept()

    def _resolve_theme_id(self) -> str:
        selected = str(self._combo_theme.currentData() or DEFAULT_THEME_ID)
        if selected != CREATE_THEME_SENTINEL:
            return selected
        try:
            theme = create_custom_theme(
                self._color_values["bg"],
                self._color_values["text"],
                self._color_values["accent"],
                name=self._edit_theme_name.text(),
            )
        except Exception:  # noqa: BLE001 - un tema no debe impedir guardar
            return DEFAULT_THEME_ID
        return theme.id

    def _collect_shortcuts(self) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for shortcut_id, edit in self._shortcut_edits.items():
            sequence = edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
            if sequence and sequence != SHORTCUT_DEFAULTS[shortcut_id]:
                mapping[shortcut_id] = sequence
        return mapping

    def _collect_media_shortcuts(self) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for shortcut_id, edit in self._media_shortcut_edits.items():
            sequence = edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
            if sequence:
                if sequence != MEDIA_SHORTCUT_DEFAULTS[shortcut_id]:
                    mapping[shortcut_id] = sequence
            else:
                # Cadena vacía = botón desactivado (no vuelve al valor por defecto).
                mapping[shortcut_id] = ""
        return mapping
