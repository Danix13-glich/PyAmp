"""Tema pendiente de aplicar: se guarda en la RAM y se borra al arrancar.

Cambiar de tema en caliente dejaba la interfaz a medias: colores y tamaños
de botones que no terminaban de sincronizarse. Por eso PyAmp **no aplica el
tema en vivo**: escribe el elegido en un archivo temporal en memoria
(``/dev/shm`` cuando existe), se reinicia, lo aplica al volver y lo borra.

Así, mientras el reductor comprime y descomprime los datos al salir y
entrar, el tema espera en RAM y no queda nada residuo en disco.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

_FILE_NAME = "pyamp-theme-pending.json"


def _ram_dir() -> Path:
    """Carpeta en RAM si la hay; si no, el temporal del sistema."""
    shm = Path("/dev/shm")
    try:
        if shm.is_dir() and os.access(shm, os.W_OK):
            return shm / "pyamp"
    except OSError:  # pragma: no cover - raro: /dev/shm ilegible
        logger.debug("no se pudo usar /dev/shm", exc_info=True)
    return Path(tempfile.gettempdir()) / "pyamp"


def pending_theme_path() -> Path:
    """Ruta del temporal del tema pendiente."""
    return _ram_dir() / _FILE_NAME


def save_pending_theme(theme_id: str) -> Path | None:
    """Deja el tema elegido en memoria, listo para el próximo arranque."""
    theme_id = str(theme_id or "").strip()
    if not theme_id:
        return None
    path = pending_theme_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"theme_id": theme_id}), encoding="utf-8")
    except OSError as exc:
        logger.warning("No se pudo guardar el tema pendiente: %s", exc)
        return None
    logger.info("Tema pendiente en RAM: %s", theme_id)
    return path


def pop_pending_theme() -> str | None:
    """Lee y **borra** el tema pendiente; siempre lo borra, también si falla."""
    path = pending_theme_path()
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as exc:
        logger.debug("Tema pendiente ilegible: %s", exc)
        _unlink_quiet(path)
        return None
    _unlink_quiet(path)
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    theme_id = str(data.get("theme_id") or "").strip()
    if theme_id:
        logger.info("Tema pendiente recuperado: %s", theme_id)
    return theme_id or None


def _unlink_quiet(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:  # pragma: no cover - best effort
        logger.debug("No se pudo borrar el tema pendiente: %s", exc)
