from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import QByteArray, QSettings

from app.i18n import DEFAULT_LANGUAGE, LANGUAGES
from app.utils.paths import APP_NAME

# ------------------------------------------------------------------ claves
KEY_VOLUME = "playback/volume"
KEY_MUTED = "playback/muted"
KEY_AUDIO_DEVICE = "playback/audio_device"
KEY_SHUFFLE = "playback/shuffle"
KEY_REPEAT = "playback/repeat"
KEY_PLAYLIST_PATHS = "playlist/paths"
KEY_PLAYLIST_INDEX = "playlist/current_index"
KEY_LAST_PLAYBACK = "playback/last"
KEY_NOTIFICATIONS_ENABLED = "notifications/enabled"
KEY_WINDOW_GEOMETRY = "window/geometry"
KEY_WINDOW_WIDTH = "window/default_width"
KEY_WINDOW_HEIGHT = "window/default_height"
KEY_VIEW_MODE = "ui/view_mode"
KEY_SHOW_SPECTRUM = "ui/show_spectrum"
KEY_SPECTRUM_ZONES = "ui/spectrum_zones"
KEY_SHOW_COVER = "ui/show_cover"
KEY_SHOW_HIDDEN = "ui/show_hidden"
KEY_THEME = "ui/theme"
KEY_LANGUAGE = "ui/language"
KEY_HEADER_ADAPT = "ui/header_adapt"
KEY_WELCOME_SHOWN = "ui/welcome_shown"
KEY_SHORTCUTS = "shortcuts/custom"
KEY_MEDIA_SHORTCUTS = "shortcuts/media"
KEY_LIBRARY_FOLDERS = "library/folders"
#: Escaneo automático de la biblioteca al abrir la app (Ajustes → General).
KEY_AUTO_SCAN = "library/auto_scan_on_start"
KEY_RADIO_STATIONS = "radio/stations"
KEY_RADIO_OVERRIDES = "radio/overrides"
KEY_RADIO_HIDDEN = "radio/hidden"
KEY_RADIO_FOUND = "radio/found"
KEY_RADIO_LAST = "radio/last"
KEY_RADIO_FAVORITES = "radio/favorites"
KEY_HISTORY_NOTIFIED = "history/notified_month"
KEY_DISK_SAVER = "system/disk_saver"
KEY_ACCESS_ALL_PLACES = "system/access_all_places"
KEY_LAST_FOLDER = "library/last_folder"

DEFAULT_VOLUME = 100

#: Tema inicial: sigue el claro/oscuro nativo del sistema.
DEFAULT_THEME_ID = "sistema"
#: Tamaño por defecto de la ventana principal (Ajustes → Apariencia).
DEFAULT_WINDOW_WIDTH = 600
DEFAULT_WINDOW_HEIGHT = 550
MIN_WINDOW_WIDTH = 480
MAX_WINDOW_WIDTH = 3840
MIN_WINDOW_HEIGHT = 360
MAX_WINDOW_HEIGHT = 2160

#: Vistas posibles del menú Ver.
VIEW_CANCIONES = "canciones"
VIEW_FAVORITOS = "favoritos"
VIEW_RADIO = "radio"
VIEW_RADIO_FAVORITOS = "radio_favoritos"
VIEW_DESCARGAS = "descargas"
VIEW_MODES = {VIEW_CANCIONES, VIEW_FAVORITOS, VIEW_RADIO, VIEW_RADIO_FAVORITOS, VIEW_DESCARGAS}
DEFAULT_VIEW_MODE = VIEW_CANCIONES

#: Ajuste automático de la cabecera cuando la ventana es estrecha
#: (Ajustes → Apariencia): reducir, desaparecer o desactivado.
HEADER_ADAPT_SHRINK = "shrink"
HEADER_ADAPT_HIDE = "hide"
HEADER_ADAPT_OFF = "off"
HEADER_ADAPT_MODES = {HEADER_ADAPT_SHRINK, HEADER_ADAPT_HIDE, HEADER_ADAPT_OFF}
DEFAULT_HEADER_ADAPT = HEADER_ADAPT_SHRINK

#: Atajos personalizables (Ajustes → Atajos): id → secuencia por defecto.
SHORTCUT_DEFAULTS: dict[str, str] = {
    "prev": "F9",
    "play_pause": "F10",
    "next": "F11",
    "lyrics": "Ctrl+L",
    "view_canciones": "Ctrl+1",
    "view_favoritos": "Ctrl+2",
    "view_radio": "Ctrl+3",
    "view_downloads": "Ctrl+4",
    "view_radio_favorites": "Ctrl+5",
    "fullscreen": "Alt+F11",
    "open_files": "Ctrl+O",
    "open_folder": "Ctrl+Shift+O",
    "load_playlist": "Ctrl+Shift+L",
    "save_playlist": "Ctrl+Shift+S",
    "settings": "Ctrl+,",
    "quit": "Ctrl+Q",
}

#: Botones multimedia que puede enviar un dispositivo Bluetooth o unos auriculares.
#: Se pueden reasignar en Ajustes → Avanzado.
MEDIA_SHORTCUT_DEFAULTS: dict[str, str] = {
    "media_previous": "Media Previous",
    "media_play_pause": "Toggle Media Play/Pause",
    "media_play": "Media Play",
    "media_pause": "Media Pause",
    "media_stop": "Media Stop",
    "media_next": "Media Next",
    "media_rewind": "Media Rewind",
    "media_fast_forward": "Media Fast Forward",
    "media_volume_down": "Volume Down",
    "media_volume_up": "Volume Up",
    "media_mute": "Volume Mute",
    "media_repeat": "Audio Repeat",
    "media_shuffle": "Audio Random Play",
}


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes", "on"}:
            return True
        if lowered in {"false", "0", "no", "off", ""}:
            return False
    return default


#: Marcador de bytes (p. ej. la geometría de la ventana) dentro del JSON.
_BYTES_MARKER = "__bytes__"


def _jsonable(value: Any) -> Any:
    """Convierte un valor de QSettings en algo serializable a JSON."""
    if isinstance(value, bool | int | float | str) or value is None:
        return value
    if isinstance(value, (bytes, bytearray, QByteArray)):
        import base64

        return {_BYTES_MARKER: base64.b64encode(bytes(value)).decode("ascii")}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return str(value)


def _from_jsonable(value: Any) -> Any:
    """Invierte :func:`_jsonable`; devuelve ``None`` si no se puede restaurar."""
    if isinstance(value, bool | int | float | str) or value is None:
        return value
    if isinstance(value, dict) and _BYTES_MARKER in value:
        import base64

        try:
            return QByteArray(base64.b64decode(str(value[_BYTES_MARKER])))
        except (ValueError, TypeError):
            return None
    if isinstance(value, list):
        return [_from_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _from_jsonable(item) for key, item in value.items()}
    return str(value)


class Settings:

    def __init__(self, path: str | Path | None = None) -> None:
        if path is not None:
            self._settings = QSettings(str(path), QSettings.Format.IniFormat)
        else:
            self._settings = QSettings(APP_NAME, APP_NAME)

    # ------------------------------------------------------------- genérico
    def value(self, key: str, default: Any = None) -> Any:
        return self._settings.value(key, default)

    def _raw(self, key: str, default: Any = None) -> Any:
        return self._settings.value(key, default)

    def set_value(self, key: str, value: Any) -> None:
        self._settings.setValue(key, value)
        self._settings.sync()

    def sync(self) -> None:
        self._settings.sync()

    def reset(self) -> None:
        # Borra solo las preferencias de PyAmp; la biblioteca y la música
        # del usuario viven fuera de QSettings y no se tocan.
        self._settings.clear()
        self._settings.sync()

    # ------------------------------------------------------- exportación .dx1
    def export_values(self) -> dict[str, Any]:
        """Todas las claves guardadas convertidas a datos JSON (para .dx1)."""
        data: dict[str, Any] = {}
        for key in self._settings.allKeys():
            data[str(key)] = _jsonable(self._settings.value(key))
        return data

    def import_values(self, data: dict[str, Any], skip: tuple[str, ...] = ()) -> int:
        """Aplica un dict exportado previamente y devuelve cuántas claves cambió.

        `window/geometry` no se importa salvo que se pida: el tamaño de la
        ventana de otro equipo no encaja en esta pantalla.
        """
        blocked = set(skip) | {KEY_WINDOW_GEOMETRY}
        count = 0
        for key, value in data.items():
            name = str(key)
            if name in blocked:
                continue
            restored = _from_jsonable(value)
            if restored is None:
                continue
            self._settings.setValue(name, restored)
            count += 1
        self._settings.sync()
        return count

    # ------------------------------------------------------------- playback
    @property
    def volume(self) -> int:
        try:
            value = int(self._raw(KEY_VOLUME, DEFAULT_VOLUME))
        except (TypeError, ValueError):
            value = DEFAULT_VOLUME
        return max(0, min(100, value))

    @volume.setter
    def volume(self, value: int) -> None:
        self.set_value(KEY_VOLUME, max(0, min(100, int(value))))

    @property
    def muted(self) -> bool:
        return _as_bool(self._raw(KEY_MUTED, False), False)

    @muted.setter
    def muted(self, value: bool) -> None:
        self.set_value(KEY_MUTED, bool(value))

    @property
    def audio_device(self) -> str:
        raw = self._raw(KEY_AUDIO_DEVICE, "")
        return str(raw or "").strip()

    @audio_device.setter
    def audio_device(self, value: str) -> None:
        self.set_value(KEY_AUDIO_DEVICE, str(value or "").strip())

    @property
    def shuffle(self) -> bool:
        return _as_bool(self._raw(KEY_SHUFFLE, False), False)

    @shuffle.setter
    def shuffle(self, value: bool) -> None:
        self.set_value(KEY_SHUFFLE, bool(value))

    @property
    def repeat(self) -> bool:
        return _as_bool(self._raw(KEY_REPEAT, False), False)

    @repeat.setter
    def repeat(self, value: bool) -> None:
        self.set_value(KEY_REPEAT, bool(value))

    # ---------------------------------------------------------- notificaciones
    @property
    def notifications_enabled(self) -> bool:
        return _as_bool(self._raw(KEY_NOTIFICATIONS_ENABLED, True), True)

    @notifications_enabled.setter
    def notifications_enabled(self, value: bool) -> None:
        self.set_value(KEY_NOTIFICATIONS_ENABLED, bool(value))

    # ------------------------------------------------------------ sistema
    @property
    def disk_saver(self) -> bool:
        """Reductor de espacio en disco (Ajustes → Avanzado). Activo por defecto."""
        return _as_bool(self._raw(KEY_DISK_SAVER, True), True)

    @disk_saver.setter
    def disk_saver(self, value: bool) -> None:
        self.set_value(KEY_DISK_SAVER, bool(value))

    # ------------------------------------------------------------- playlist
    @property
    def playlist_paths(self) -> list[str]:
        raw = self._raw(KEY_PLAYLIST_PATHS, [])
        if raw is None:
            return []
        if isinstance(raw, str):
            return [raw] if raw else []
        return [str(item) for item in raw]

    @playlist_paths.setter
    def playlist_paths(self, paths: list[str]) -> None:
        self.set_value(KEY_PLAYLIST_PATHS, [str(p) for p in paths])

    @property
    def playlist_index(self) -> int:
        try:
            return max(-1, int(self._raw(KEY_PLAYLIST_INDEX, -1)))
        except (TypeError, ValueError):
            return -1

    @playlist_index.setter
    def playlist_index(self, index: int) -> None:
        self.set_value(KEY_PLAYLIST_INDEX, int(index))

    @property
    def last_playback(self) -> dict[str, str | int] | None:
        raw = self._raw(KEY_LAST_PLAYBACK, "")
        if not raw:
            return None
        if isinstance(raw, str):
            try:
                data = json.loads(raw)
            except (TypeError, ValueError):
                return None
        elif isinstance(raw, dict):
            data = raw
        else:
            return None
        if not isinstance(data, dict):
            return None
        path = str(data.get("path", "")).strip()
        try:
            position_ms = int(data.get("position_ms", 0))
        except (TypeError, ValueError):
            return None
        state = str(data.get("state", "paused"))
        if not path or position_ms <= 0:
            return None
        if state not in {"playing", "paused"}:
            state = "paused"
        return {"path": path, "position_ms": position_ms, "state": state}

    @last_playback.setter
    def last_playback(self, value: dict[str, str | int] | None) -> None:
        data = value or {}
        path = str(data.get("path", "")).strip()
        try:
            position_ms = int(data.get("position_ms", 0))
        except (TypeError, ValueError):
            position_ms = 0
        state = str(data.get("state", "paused"))
        if state not in {"playing", "paused"}:
            state = "paused"
        if not path or position_ms <= 0:
            self.set_value(KEY_LAST_PLAYBACK, "")
            return
        payload = {"path": path, "position_ms": position_ms, "state": state}
        self.set_value(KEY_LAST_PLAYBACK, json.dumps(payload, ensure_ascii=False))

    # --------------------------------------------------------------- ventana
    @property
    def window_geometry(self) -> QByteArray | None:
        value = self._settings.value(KEY_WINDOW_GEOMETRY)
        if isinstance(value, QByteArray):
            return value
        return None

    @window_geometry.setter
    def window_geometry(self, geometry: QByteArray) -> None:
        self.set_value(KEY_WINDOW_GEOMETRY, geometry)

    @property
    def window_width(self) -> int:
        return self._clamp_int(
            KEY_WINDOW_WIDTH, DEFAULT_WINDOW_WIDTH, MIN_WINDOW_WIDTH, MAX_WINDOW_WIDTH
        )

    @window_width.setter
    def window_width(self, value: int) -> None:
        self.set_value(KEY_WINDOW_WIDTH, max(MIN_WINDOW_WIDTH, min(MAX_WINDOW_WIDTH, int(value))))

    @property
    def window_height(self) -> int:
        return self._clamp_int(
            KEY_WINDOW_HEIGHT, DEFAULT_WINDOW_HEIGHT, MIN_WINDOW_HEIGHT, MAX_WINDOW_HEIGHT
        )

    @window_height.setter
    def window_height(self, value: int) -> None:
        self.set_value(
            KEY_WINDOW_HEIGHT, max(MIN_WINDOW_HEIGHT, min(MAX_WINDOW_HEIGHT, int(value)))
        )

    def _clamp_int(self, key: str, default: int, minimum: int, maximum: int) -> int:
        try:
            value = int(self._raw(key, default))
        except (TypeError, ValueError):
            value = default
        return max(minimum, min(maximum, value))

    @property
    def view_mode(self) -> str:
        raw = self._raw(KEY_VIEW_MODE, DEFAULT_VIEW_MODE)
        value = str(raw).strip().lower() if raw is not None else ""
        return value if value in VIEW_MODES else DEFAULT_VIEW_MODE

    @view_mode.setter
    def view_mode(self, value: str) -> None:
        if value in VIEW_MODES:
            self.set_value(KEY_VIEW_MODE, value)

    @property
    def show_spectrum(self) -> bool:
        return _as_bool(self._raw(KEY_SHOW_SPECTRUM, True), True)

    @show_spectrum.setter
    def show_spectrum(self, value: bool) -> None:
        self.set_value(KEY_SHOW_SPECTRUM, bool(value))

    @property
    def spectrum_zones(self) -> int:
        try:
            value = int(self._raw(KEY_SPECTRUM_ZONES, 2))
        except (TypeError, ValueError):
            value = 2
        return 1 if value == 1 else 2

    @spectrum_zones.setter
    def spectrum_zones(self, value: int) -> None:
        self.set_value(KEY_SPECTRUM_ZONES, 1 if int(value) == 1 else 2)

    @property
    def show_cover(self) -> bool:
        return _as_bool(self._raw(KEY_SHOW_COVER, True), True)

    @show_cover.setter
    def show_cover(self, value: bool) -> None:
        self.set_value(KEY_SHOW_COVER, bool(value))

    @property
    def show_hidden(self) -> bool:
        return _as_bool(self._raw(KEY_SHOW_HIDDEN, False), False)

    @show_hidden.setter
    def show_hidden(self, value: bool) -> None:
        self.set_value(KEY_SHOW_HIDDEN, bool(value))

    @property
    def access_all_places(self) -> bool:
        return _as_bool(self._raw(KEY_ACCESS_ALL_PLACES, False), False)

    @access_all_places.setter
    def access_all_places(self, value: bool) -> None:
        self.set_value(KEY_ACCESS_ALL_PLACES, bool(value))

    @property
    def last_folder(self) -> str:
        raw = self._raw(KEY_LAST_FOLDER, "")
        return str(raw or "").strip()

    @last_folder.setter
    def last_folder(self, value: str) -> None:
        self.set_value(KEY_LAST_FOLDER, str(value or "").strip())

    @property
    def theme_id(self) -> str:
        raw = self._raw(KEY_THEME, DEFAULT_THEME_ID)
        value = str(raw).strip() if raw is not None else ""
        return value or DEFAULT_THEME_ID

    @theme_id.setter
    def theme_id(self, value: str) -> None:
        self.set_value(KEY_THEME, str(value).strip())

    @property
    def language_configured(self) -> bool:
        return self._settings.contains(KEY_LANGUAGE)

    @property
    def language(self) -> str:
        raw = self._raw(KEY_LANGUAGE, DEFAULT_LANGUAGE)
        value = str(raw).strip().lower() if raw is not None else ""
        return value if value in LANGUAGES else DEFAULT_LANGUAGE

    @language.setter
    def language(self, value: str) -> None:
        key = str(value).strip().lower()
        self.set_value(KEY_LANGUAGE, key if key in LANGUAGES else DEFAULT_LANGUAGE)

    @property
    def welcome_shown(self) -> bool:
        """La guía de bienvenida se muestra solo la primera vez."""
        return _as_bool(self._raw(KEY_WELCOME_SHOWN, False), False)

    @welcome_shown.setter
    def welcome_shown(self, value: bool) -> None:
        self.set_value(KEY_WELCOME_SHOWN, bool(value))

    # ------------------------------------------------------------ biblioteca
    @property
    def library_folders(self) -> list[str]:
        raw = self._raw(KEY_LIBRARY_FOLDERS, [])
        if raw is None:
            return []
        if isinstance(raw, str):
            return [raw] if raw else []
        return [str(item) for item in raw]

    @library_folders.setter
    def library_folders(self, folders: list[str]) -> None:
        clean: list[str] = []
        for folder in folders:
            text = str(folder).strip()
            if text and text not in clean:
                clean.append(text)
        self.set_value(KEY_LIBRARY_FOLDERS, clean)

    @property
    def auto_scan_on_start(self) -> bool:
        """Escanea las carpetas guardadas cada vez que se abre PyAmp."""
        return _as_bool(self._raw(KEY_AUTO_SCAN, True), True)

    @auto_scan_on_start.setter
    def auto_scan_on_start(self, value: bool) -> None:
        self.set_value(KEY_AUTO_SCAN, bool(value))

    # --------------------------------------------------------------- atajos
    @property
    def shortcuts(self) -> dict[str, str]:
        raw = self._raw(KEY_SHORTCUTS, "")
        if not raw:
            return {}
        try:
            data = json.loads(str(raw))
        except (json.JSONDecodeError, TypeError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {str(key): str(value) for key, value in data.items()}

    @shortcuts.setter
    def shortcuts(self, mapping: dict[str, str]) -> None:
        clean = {str(key): str(value) for key, value in mapping.items() if str(key)}
        self.set_value(KEY_SHORTCUTS, json.dumps(clean, ensure_ascii=False, sort_keys=True))

    @property
    def media_shortcuts(self) -> dict[str, str]:
        raw = self._raw(KEY_MEDIA_SHORTCUTS, "")
        if not raw:
            return {}
        try:
            data = json.loads(str(raw))
        except (json.JSONDecodeError, TypeError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {str(key): str(value) for key, value in data.items()}

    @media_shortcuts.setter
    def media_shortcuts(self, mapping: dict[str, str]) -> None:
        clean = {str(key): str(value) for key, value in mapping.items() if str(key)}
        self.set_value(KEY_MEDIA_SHORTCUTS, json.dumps(clean, ensure_ascii=False, sort_keys=True))

    # ------------------------------------------------------------------ radio
    @property
    def radio_stations(self) -> str:
        raw = self._raw(KEY_RADIO_STATIONS, "")
        return str(raw) if raw else ""

    @radio_stations.setter
    def radio_stations(self, value: str) -> None:
        self.set_value(KEY_RADIO_STATIONS, str(value))

    @property
    def radio_overrides(self) -> str:
        raw = self._raw(KEY_RADIO_OVERRIDES, "")
        return str(raw) if raw else ""

    @radio_overrides.setter
    def radio_overrides(self, value: str) -> None:
        self.set_value(KEY_RADIO_OVERRIDES, str(value))

    @property
    def radio_hidden(self) -> str:
        raw = self._raw(KEY_RADIO_HIDDEN, "")
        return str(raw) if raw else ""

    @radio_hidden.setter
    def radio_hidden(self, value: str) -> None:
        self.set_value(KEY_RADIO_HIDDEN, str(value))

    @property
    def radio_found(self) -> str:
        raw = self._raw(KEY_RADIO_FOUND, "")
        return str(raw) if raw else ""

    @radio_found.setter
    def radio_found(self, value: str) -> None:
        self.set_value(KEY_RADIO_FOUND, str(value))

    @property
    def radio_favorites(self) -> str:
        raw = self._raw(KEY_RADIO_FAVORITES, "")
        return str(raw) if raw else ""

    @radio_favorites.setter
    def radio_favorites(self, value: str) -> None:
        self.set_value(KEY_RADIO_FAVORITES, str(value))

    @property
    def last_radio_station(self) -> dict[str, str] | None:
        raw = self._raw(KEY_RADIO_LAST, "")
        if not raw:
            return None
        if isinstance(raw, str):
            try:
                data = json.loads(raw)
            except (TypeError, ValueError):
                return None
        elif isinstance(raw, dict):
            data = raw
        else:
            return None
        if not isinstance(data, dict):
            return None
        url = str(data.get("url", "")).strip()
        if not url:
            return None
        return {
            "name": str(data.get("name", "")).strip(),
            "url": url,
            "genre": str(data.get("genre", "")).strip(),
            "country": str(data.get("country", "")).strip(),
        }

    @last_radio_station.setter
    def last_radio_station(self, station: dict[str, str] | None) -> None:
        values = station or {}
        url = str(values.get("url", "")).strip()
        if not url:
            self.set_value(KEY_RADIO_LAST, "")
            return
        data = {
            "name": str(values.get("name", "")).strip(),
            "url": url,
            "genre": str(values.get("genre", "")).strip(),
            "country": str(values.get("country", "")).strip(),
        }
        self.set_value(KEY_RADIO_LAST, json.dumps(data, ensure_ascii=False))

    # --------------------------------------------------------------- historial
    @property
    def history_notified_month(self) -> str:
        raw = self._raw(KEY_HISTORY_NOTIFIED, "")
        return str(raw) if raw else ""

    @history_notified_month.setter
    def history_notified_month(self, value: str) -> None:
        self.set_value(KEY_HISTORY_NOTIFIED, str(value))


_instance: Settings | None = None


def get_settings() -> Settings:
    global _instance
    if _instance is None:
        _instance = Settings()
    return _instance
