"""Foto de cada emisora para el «reproduciendo ahora» (cabecera y MPRIS).

La imagen se descarga del favicon que facilita RadioBrowser y se guarda en la
carpeta ``src/resources/icons`` del proyecto en desarrollo (o, si no se puede
escribir ahí, en la carpeta de datos de la app). Si la emisora no tiene foto,
la propia aplicación genera un rótulo con sus iniciales y lo guarda en el mismo
sitio.
"""

from __future__ import annotations

import hashlib
import logging
import re
import urllib.request
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from app.library.models import RadioStation
from app.utils.paths import DATA_DIR

logger = logging.getLogger(__name__)

#: Tamaño máximo razonable para un icono remoto.
_MAX_BYTES = 3 * 1024 * 1024
_TIMEOUT_S = 10.0
_USER_AGENT = "PyAmp/1.0 (+https://github.com/Danix13-glich/PyAmp)"

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".bmp"}


def _project_icons_dir() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyamp.spec").is_file():
            return parent / "src" / "resources" / "icons"
    return None


def station_icons_dir() -> Path:
    """Carpeta donde se guardan las fotos de las emisoras."""
    candidate = _project_icons_dir()
    if candidate is not None:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".pyamp-write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except OSError as exc:  # sin permisos: usamos los datos de la app
            logger.debug("Sin escritura en %s: %s", candidate, exc)
    fallback = DATA_DIR / "icons"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def _slug(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
    return slug[:48] or "emisora"


def _suffix(url: str, *, default: str = ".png") -> str:
    path = url.split("?", 1)[0].split("#", 1)[0]
    suffix = Path(path).suffix.lower()
    return suffix if suffix in _IMAGE_SUFFIXES else default


def station_art_path(station: RadioStation) -> Path:
    """Ruta local de la foto de la emisora (única por emisora)."""
    digest = hashlib.sha1(station.url.encode("utf-8", "replace")).hexdigest()[:8]
    suffix = _suffix(station.favicon)
    return station_icons_dir() / f"{_slug(station.name)}_{digest}{suffix}"


def _download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(request, timeout=_TIMEOUT_S) as response:  # noqa: S310
        data = response.read(_MAX_BYTES + 1)
    if not data or len(data) > _MAX_BYTES:
        raise ValueError("respuesta vacía o demasiado grande")
    return data


class StationArtWorker(QThread):
    """Descarga la foto de la emisora sin bloquear la interfaz."""

    #: Guarda la ruta de la imagen descargada.
    art_ready = Signal(str)
    #: No se pudo obtener foto: hay que generar el rótulo de reserva.
    art_failed = Signal(object)  # RadioStation

    def __init__(self, station: RadioStation, parent: object | None = None) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self._station = station

    @property
    def station(self) -> RadioStation:
        return self._station

    def run(self) -> None:  # noqa: C901 - flujo lineal de descarga/validación
        station = self._station
        target = station_art_path(station)
        try:
            if target.is_file() and target.stat().st_size > 0:
                self.art_ready.emit(str(target))
                return
            if not station.favicon.strip():
                raise ValueError("la emisora no declara foto")
            data = _download(station.favicon.strip())
            temp = target.with_name(f"{target.name}.part")
            temp.write_bytes(data)
            image = QImage(str(temp))
            if image.isNull():
                temp.unlink(missing_ok=True)
                raise ValueError("imagen ilegible")
            temp.replace(target)
            logger.info("Foto de emisora guardada: %s", target.name)
            self.art_ready.emit(str(target))
        except Exception as exc:  # noqa: BLE001 - la radio no se detiene por un icono
            logger.debug("Sin foto de %s: %s", station.name, exc)
            self.art_failed.emit(station)
