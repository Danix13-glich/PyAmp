"""Exportación e importación de la configuración de PyAmp en formato JSON.

El archivo ``.json`` guarda metadatos y secciones en JSON puro, legible y
parseable por cualquier herramienta. También se acepta el antiguo ``.dx1``
(Markdown con bloques JSON) para no romper copias anteriores.
"""

from __future__ import annotations

import json
import logging
import platform
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.settings import Settings
from app.version import __version__

logger = logging.getLogger(__name__)

#: Identificador y versión del formato.
DX1_FORMAT = "pyamp-config"
DX1_VERSION = 2
DX1_SUFFIX = ".json"
DX1_FILTER = "Configuración PyAmp (*.json)"

#: Títulos de sección del documento.
SECTION_INTERFACE = "Interfaz"
SECTION_LIBRARY = "Biblioteca"
SECTION_RADIO = "Radio"
SECTION_HISTORY = "Historial"
SECTION_SYSTEM = "Sistema"

_SAFE_ID = re.compile(r"[^A-Za-z0-9_-]")


# ------------------------------------------------------------------ exportar
def export_dx1(
    path: str | Path,
    settings: Settings,
    library: Any = None,
    radio: Any = None,
) -> Path:
    """Escribe toda la información transportable de la app en ``path``.

    `library` es opcionalmente un :class:`~app.library.database.LibraryDatabase`
    y `radio` un :class:`~app.radio.stations.RadioLibrary`; sin ellos las
    secciones correspondientes solo incluyen lo que hay en Ajustes.
    """
    destination = Path(path)
    if destination.suffix.lower() != DX1_SUFFIX:
        destination = destination.with_suffix(DX1_SUFFIX)

    meta = {
        "formato": DX1_FORMAT,
        "version": str(DX1_VERSION),
        "aplicacion": __version__,
        "creado": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sistema": platform.platform(),
        "python": platform.python_version(),
    }
    sections = [
        (SECTION_INTERFACE, _interface_block(settings)),
        (SECTION_LIBRARY, _library_block(settings, library)),
        (SECTION_RADIO, _radio_block(settings, radio)),
        (SECTION_HISTORY, _history_block(library)),
        (SECTION_SYSTEM, _system_block(settings)),
    ]
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(_render(meta, sections), encoding="utf-8")
    logger.info("configuración exportada a %s", destination)
    return destination


def _render(meta: dict[str, str], sections: list[tuple[str, dict[str, Any]]]) -> str:
    payload = {
        "formato": DX1_FORMAT,
        "version": DX1_VERSION,
        "meta": meta,
        "secciones": dict(sections),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _theme_block(settings: Settings) -> dict[str, Any]:
    """Tema activo; si es personalizado se lleva también su archivo completo."""
    from app.themes import get_theme, is_custom_theme
    from app.themes.manager import find_custom_theme_path

    theme_id = settings.theme_id
    block: dict[str, Any] = {"id": theme_id, "personalizado": False}
    try:
        theme = get_theme(theme_id)
    except Exception:  # noqa: BLE001 - un tema roto no debe tumbar el export
        return block
    block.update(
        {
            "id": theme.id,
            "nombre": theme.name,
            "nativo": theme.native,
            "tono_espectro": theme.spectrum_hue,
            "personalizado": is_custom_theme(theme.id),
            "colores": dict(theme.colors),
        }
    )
    if block["personalizado"]:
        custom_path = find_custom_theme_path(theme.id)
        if custom_path is not None:
            try:
                block["archivo"] = json.loads(custom_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                logger.warning("no se pudo leer el tema personalizado %s", custom_path)
    return block


def _interface_block(settings: Settings) -> dict[str, Any]:
    return {
        "idioma": settings.language,
        "tema": _theme_block(settings),
        "vista": settings.view_mode,
        "tamano_ventana": [settings.window_width, settings.window_height],
        "espectro": settings.show_spectrum,
        "zonas_espectro": settings.spectrum_zones,
        "caratula": settings.show_cover,
        "ocultos": settings.show_hidden,
        "atajos": settings.shortcuts,
        "atajos_multimedia": settings.media_shortcuts,
    }


def _library_block(settings: Settings, library: Any) -> dict[str, Any]:
    block: dict[str, Any] = {
        "carpetas": settings.library_folders,
        "escaneo_automatico": settings.auto_scan_on_start,
        "listas": settings.playlist_paths,
        "ultima_cancion": settings.last_playback,
    }
    if library is None:
        return block
    try:
        stats = library.stats()
        favorites = library.favorite_tracks()
    except Exception:  # noqa: BLE001 - la BD no debe tumbar el export
        logger.exception("no se pudo leer la biblioteca para el .json")
        return block
    block.update(
        {
            "canciones": int(stats.get("tracks", 0)),
            "artistas": int(stats.get("artists", 0)),
            "albumes": int(stats.get("albums", 0)),
            "listas_creadas": int(stats.get("playlists", 0)),
            "favoritos": len(favorites),
            "favoritos_titulos": [track.display_title for track in favorites[:500]],
        }
    )
    return block


def _radio_block(settings: Settings, radio: Any) -> dict[str, Any]:
    stations: list[dict[str, Any]] = []
    if radio is not None:
        try:
            stations = [
                {
                    "name": station.name,
                    "url": station.url,
                    "genre": station.genre,
                    "country": station.country,
                    "favicon": station.favicon,
                }
                for station in radio.stations()
            ]
        except Exception:  # noqa: BLE001
            logger.exception("no se pudieron leer las emisoras para el .json")
    return {
        "emisoras": len(stations),
        "estaciones": stations,
        "ultima": settings.last_radio_station,
    }


def _history_block(library: Any) -> dict[str, Any]:
    block: dict[str, Any] = {"busquedas": 0, "descargas": 0, "reproducciones": 0}
    if library is None:
        return block
    try:
        block["busquedas"] = len(library.search_history())
        block["descargas"] = len(library.download_history())
        row = library.connection.execute("SELECT COUNT(*) AS n FROM play_history").fetchone()
        block["reproducciones"] = int(row["n"]) if row is not None else 0
    except Exception:  # noqa: BLE001
        logger.exception("no se pudo leer el historial para el .json")
    return block


def _system_block(settings: Settings) -> dict[str, Any]:
    return {
        "notificaciones": settings.notifications_enabled,
        "reductor": settings.disk_saver,
        "escaneo_automatico": settings.auto_scan_on_start,
        "salida_audio": settings.audio_device,
        # Volcado completo: es lo que permite restaurar todo en otro equipo.
        "ajustes": settings.export_values(),
    }


# ------------------------------------------------------------------ importar
def parse_dx1(text: str) -> dict[str, Any]:
    """Divide un JSON (o un antiguo ``.dx1``) en meta y secciones."""
    stripped = text.lstrip()
    if stripped.startswith("{"):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            raw_sections = payload.get("secciones", payload.get("sections", {}))
            json_sections = raw_sections if isinstance(raw_sections, dict) else {}
            json_meta = payload.get("meta", {})
            return {
                "meta": json_meta if isinstance(json_meta, dict) else {},
                "sections": {str(k): v for k, v in json_sections.items()},
            }
    meta: dict[str, str] = {}
    sections: dict[str, Any] = {}
    current: str | None = None
    in_code = False
    buffer: list[str] = []

    for line in text.splitlines():
        stripped = line.strip()
        if in_code:
            if stripped.startswith("```"):
                in_code = False
                payload = "\n".join(buffer).strip()
                if current and payload:
                    try:
                        sections[current] = json.loads(payload)
                    except json.JSONDecodeError:
                        logger.warning("bloque JSON inválido en la sección %s", current)
                buffer = []
            else:
                buffer.append(line)
            continue
        if stripped.startswith("```"):
            in_code = True
            buffer = []
            continue
        if stripped.startswith("## "):
            current = stripped[3:].strip()
            continue
        if stripped.startswith("# "):
            current = None
            continue
        if current is None and stripped.startswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if (
                len(cells) == 2
                and cells[0]
                and not cells[0].startswith("-")
                and cells[0].lower() != "campo"
            ):
                meta[cells[0]] = cells[1]
    return {"meta": meta, "sections": sections}


def import_dx1(path: str | Path, settings: Settings) -> dict[str, Any]:
    """Aplica un archivo JSON y devuelve un resumen de lo que se restauró."""
    source = Path(path)
    parsed = parse_dx1(source.read_text(encoding="utf-8", errors="replace"))
    sections = parsed["sections"]
    summary: dict[str, Any] = {
        "meta": parsed["meta"],
        "settings": 0,
        "theme": False,
        "sections": sorted(sections),
    }

    previous_theme = settings.theme_id
    system = sections.get(SECTION_SYSTEM)
    adjustments = system.get("ajustes") if isinstance(system, dict) else None
    if isinstance(adjustments, dict):
        summary["settings"] = settings.import_values(adjustments)

    interfaz = sections.get(SECTION_INTERFACE)
    theme = interfaz.get("tema") if isinstance(interfaz, dict) else None
    if isinstance(theme, dict):
        summary["theme"] = _restore_theme(theme, settings, previous_theme)

    settings.sync()
    logger.info("configuración importada desde %s (%s)", source, summary["meta"])
    return summary


def _restore_theme(theme: dict[str, Any], settings: Settings, fallback: str) -> bool:
    """Vuelve a escribir el JSON de un tema personalizado y lo activa.

    Si el tema no existe aquí (ni lo hemos podido guardar) se mantiene el
    que había, para no dejar la app apuntando a un tema inexistente.
    """
    theme_id = str(theme.get("id") or "").strip()
    if not theme_id:
        return False
    written = False
    payload = theme.get("archivo")
    if isinstance(payload, dict):
        from app.utils.paths import THEMES_DIR

        try:
            THEMES_DIR.mkdir(parents=True, exist_ok=True)
            target = THEMES_DIR / f"{_SAFE_ID.sub('_', theme_id)}.json"
            target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            written = True
        except OSError:
            logger.exception("no se pudo guardar el tema %s", theme_id)
    if not written:
        from app.themes import load_themes

        if theme_id not in load_themes():
            settings.theme_id = fallback
            return False
    settings.theme_id = theme_id
    return True
