"""Búsqueda, vista previa y descarga de audio con yt-dlp.

Este módulo no importa ``yt_dlp`` a nivel superior: se trae bajo demanda para
que la app arranque aunque aún no esté instalada la dependencia.
"""

from __future__ import annotations

import contextlib
import importlib
import importlib.util
import logging
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: Número de resultados que devuelve una búsqueda.
SEARCH_LIMIT = 10
#: Formatos ofrecidos en el diálogo de descarga: id → etiqueta.
DOWNLOAD_FORMATS: dict[str, str] = {
    "m4a": "M4A (mejor calidad, sin recodificar)",
    "mp3": "MP3 (recodificado, necesita FFmpeg)",
    "best": "Mejor disponible (formato original)",
}

#: Carácteres que no puede llevar un nombre de archivo (más «%», que
#: yt-dlp interpreta como plantilla de nombre).
_INVALID_NAME = re.compile(r'[\\/:*?"<>|%&\x00-\x1f]')
#: Longitud máxima del nombre que el usuario escribe a mano.
MAX_FILENAME_LEN = 120


def safe_filename(name: str) -> str:
    """Limpia un nombre de archivo escrito por el usuario.

    Devuelve vacío si, tras limpiar, no queda nada utilizable: en ese caso
    la descarga usa el título original del vídeo.
    """
    cleaned = _INVALID_NAME.sub("", str(name or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned[:MAX_FILENAME_LEN].strip(" .")


def _outtmpl(filename: str) -> str:
    """Plantilla de nombre de yt-dlp: la del usuario o la original."""
    stem = safe_filename(filename)
    return f"{stem}.%(ext)s" if stem else "%(title)s.%(ext)s"


def is_url(text: str) -> bool:
    return text.strip().lower().startswith(("http://", "https://"))


def is_available() -> bool:
    return importlib.util.find_spec("yt_dlp") is not None


def ffmpeg_location() -> str | None:
    """Ruta al FFmpeg incluido con PyAmp o al del sistema.

    ``imageio-ffmpeg`` empaqueta un binario estático dentro del runtime de
    PyAmp: no crea una aplicación aparte, no aparece en el menú del sistema y
    no necesita que el usuario instale nada. Si no estuviera, se usa el
    FFmpeg del sistema como respaldo.
    """
    system = shutil.which("ffmpeg")
    if system:
        return system
    try:
        import imageio_ffmpeg

        bundled = Path(imageio_ffmpeg.get_ffmpeg_exe())
        if bundled.is_file():
            return str(bundled)
    except Exception as exc:  # noqa: BLE001 - el binario incluido es opcional
        logger.debug("FFmpeg incluido no disponible: %s", exc)
    return None


def ffmpeg_available() -> bool:
    return ffmpeg_location() is not None


def ensure_available() -> str | None:
    """Asegura que ``yt_dlp`` se pueda importar. Devuelve un error o ``None``."""
    if is_available():
        return None
    logger.info("yt-dlp no está instalado; se intenta instalar automáticamente")
    command = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "yt-dlp"]
    if sys.prefix == sys.base_prefix:
        command.append("--user")
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=240, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"No se pudo ejecutar pip para instalar yt-dlp: {exc}"
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip().splitlines()
        tail = detail[-1] if detail else "error desconocido"
        return f"No se pudo instalar yt-dlp: {tail}"
    importlib.invalidate_caches()
    if not is_available():
        return "yt-dlp se instaló pero no se pudo cargar. Reinicia PyAmp e inténtalo de nuevo."
    return None


def _module() -> Any:
    return importlib.import_module("yt_dlp")


def _entry_url(entry: dict[str, Any]) -> str:
    for key in ("webpage_url", "original_url", "url"):
        value = str(entry.get(key) or "").strip()
        if value.startswith(("http://", "https://")):
            return value
    video_id = str(entry.get("id") or "").strip()
    extractor = str(entry.get("extractor_key") or entry.get("ie_key") or "").casefold()
    if video_id and "youtube" in extractor:
        return f"https://www.youtube.com/watch?v={video_id}"
    if video_id:
        return str(entry.get("url") or video_id)
    return ""


def _entry_to_result(entry: dict[str, Any]) -> dict[str, object] | None:
    title = str(entry.get("title") or "").strip()
    url = _entry_url(entry)
    if not title or not url:
        return None
    artist = str(
        entry.get("uploader")
        or entry.get("artist")
        or entry.get("channel")
        or entry.get("creator")
        or ""
    ).strip()
    duration = entry.get("duration")
    try:
        duration_ms = max(0, int(float(duration) * 1000)) if duration else 0
    except (TypeError, ValueError):
        duration_ms = 0
    return {
        "title": title,
        "artist": artist,
        "duration_ms": duration_ms,
        "url": url,
        "thumbnail": str(entry.get("thumbnail") or ""),
    }


def search(query: str, limit: int = SEARCH_LIMIT) -> list[dict[str, object]]:
    """Busca en YouTube o extrae una canción si la entrada es un enlace."""
    yt_dlp = _module()
    text = query.strip()
    if not text:
        return []
    if is_url(text):
        target = text
        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "extract_flat": "in_playlist",
        }
    else:
        target = f"ytsearch{max(1, int(limit))}:{text}"
        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": "in_playlist",
            "noplaylist": True,
        }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(target, download=False)
    if not isinstance(info, dict):
        return []
    entries = info.get("entries")
    raw_entries = list(entries) if isinstance(entries, (list, tuple)) else [info]
    results: list[dict[str, object]] = []
    for raw in raw_entries:
        if not isinstance(raw, dict):
            continue
        item = _entry_to_result(raw)
        if item is not None:
            results.append(item)
        if len(results) >= limit:
            break
    return results


def resolve_audio_url(url: str) -> tuple[str, str, str]:
    """Devuelve (url directa de audio, título, artista) para preescuchar."""
    yt_dlp = _module()
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "format": "bestaudio/best",
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not isinstance(info, dict):
        raise RuntimeError("No se pudo leer el enlace")
    entries = info.get("entries")
    if isinstance(entries, (list, tuple)) and entries:
        first = entries[0]
        if isinstance(first, dict):
            info = first
    direct = str(info.get("url") or "").strip()
    if not direct.startswith(("http://", "https://")):
        raise RuntimeError("No se encontró una pista de audio reproducible")
    title = str(info.get("title") or "").strip()
    artist = str(
        info.get("uploader")
        or info.get("artist")
        or info.get("channel")
        or info.get("creator")
        or ""
    ).strip()
    return direct, title, artist


def download(
    url: str,
    folder: str | Path,
    fmt: str = "m4a",
    progress_cb: Callable[[int], None] | None = None,
    filename: str = "",
) -> str:
    """Descarga ``url`` en ``folder``. Devuelve la ruta final del archivo.

    ``filename`` permite elegir el nombre del archivo (sin extensión); si
    está vacío se usa el título original, como siempre.
    """
    yt_dlp = _module()
    target_dir = Path(folder).expanduser()
    target_dir.mkdir(parents=True, exist_ok=True)

    if fmt == "mp3":
        if not ffmpeg_available():
            raise RuntimeError("No se encontró el FFmpeg incluido con PyAmp")
        format_selector = "bestaudio/best"
        postprocessors: list[dict[str, Any]] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "0",
            }
        ]
    elif fmt == "best":
        format_selector = "bestaudio/best"
        postprocessors = []
    else:
        # M4A sin recodificar cuando existe; si no, el mejor audio disponible.
        format_selector = "bestaudio[ext=m4a]/bestaudio/best"
        postprocessors = []

    final_path = ""

    def _hook(status: dict[str, Any]) -> None:
        nonlocal final_path
        if status.get("status") == "downloading" and progress_cb is not None:
            total = status.get("total_bytes") or status.get("total_bytes_estimate")
            downloaded = status.get("downloaded_bytes")
            if total and downloaded:
                with contextlib.suppress(TypeError, ValueError, ZeroDivisionError):
                    progress_cb(max(0, min(100, int(float(downloaded) * 100 / float(total)))))
        elif status.get("status") == "finished" and progress_cb is not None:
            progress_cb(100)
        filename = str(status.get("filename") or "")
        if filename:
            final_path = filename

    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "outtmpl": str(target_dir / _outtmpl(filename)),
        "format": format_selector,
        "progress_hooks": [_hook],
        "postprocessor_hooks": [_hook],
    }
    if postprocessors:
        opts["postprocessors"] = postprocessors
    location = ffmpeg_location()
    if location:
        opts["ffmpeg_location"] = location

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    if not isinstance(info, dict):
        raise RuntimeError("La descarga no devolvió información")
    requested = info.get("requested_downloads")
    if isinstance(requested, (list, tuple)) and requested:
        first = requested[0]
        if isinstance(first, dict):
            candidate = str(first.get("filepath") or "")
            if candidate:
                final_path = candidate
    if not final_path:
        with contextlib.suppress(Exception):  # mejor el último filename conocido
            final_path = str(ydl.prepare_filename(info))
    if not final_path or not Path(final_path).is_file():
        raise RuntimeError("La descarga terminó pero no se encontró el archivo")
    resolved = Path(final_path).resolve()
    _embed_thumbnail(info, resolved)
    return str(resolved)


def _fetch_bytes(url: str, timeout: float = 20.0) -> bytes:
    """Descarga un binario pequeño (la carátula del vídeo)."""
    import urllib.request

    request = urllib.request.Request(  # noqa: S310 - URL viene de yt-dlp
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (PyAmp)",
            "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        data = bytes(response.read())
    if not data:
        raise ValueError("respuesta vacía")
    return data


def _thumbnail_urls(info: dict[str, Any]) -> list[str]:
    """Todas las imágenes del resultado, de la mejor a la peor.

    ``thumbnail`` no siempre está (o llega una 404): por eso se recogen
    también ``thumbnails`` y los extras por extractor.
    """
    urls: list[str] = []

    def _add(value: object) -> None:
        candidate = str(value or "").strip()
        if candidate.startswith(("http://", "https://")) and candidate not in urls:
            urls.append(candidate)

    _add(info.get("thumbnail"))
    thumbnails = info.get("thumbnails")
    if isinstance(thumbnails, (list, tuple)):
        for item in reversed(thumbnails):
            if isinstance(item, dict):
                _add(item.get("url"))
    for key in ("album_art", "banner"):
        _add(info.get(key))
    entries = info.get("entries")
    if isinstance(entries, (list, tuple)):
        for entry in entries:
            if isinstance(entry, dict):
                for nested in _thumbnail_urls(entry):
                    _add(nested)
                break
    return urls


def _image_mime(data: bytes) -> str | None:
    """Formato real de la imagen por sus primeros bytes (None = desconocido)."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:2] == b"BM":
        return "image/bmp"
    return None


def _decodes(data: bytes) -> bool:
    """¿Puede leerse la imagen? Evita incrustar páginas de error o basura."""
    try:
        from PySide6.QtGui import QImage

        return not QImage.fromData(data).isNull()
    except Exception:  # noqa: BLE001 - sin Qt disponible se fía de la firma
        return True


def _to_png(data: bytes) -> bytes | None:
    """Convierte una imagen que muchos reproductores ignoran a PNG."""
    try:
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtGui import QImage

        image = QImage.fromData(data)
        if image.isNull():
            return None
        buffer = QBuffer()
        if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
            return None
        saved = image.save(buffer, "PNG")
        payload = bytes(buffer.data()) if saved else b""
        buffer.close()
        return payload or None
    except Exception as exc:  # noqa: BLE001
        logger.debug("no se pudo convertir la carátula: %s", exc)
        return None


def _image_payload(data: bytes) -> tuple[bytes, str] | None:
    """Imagen lista para incrustar: PNG/JPEG válidos, convertiendo si hace falta."""
    mime = _image_mime(data)
    if mime not in {"image/png", "image/jpeg"}:
        # WebP/GIF/BMP (o un HTML de error): o se pasa a PNG o se descarta.
        converted = _to_png(data) if mime or _decodes(data) else None
        return (converted, "image/png") if converted else None
    if not _decodes(data):
        return None
    return data, mime


def _embed_thumbnail(info: dict[str, Any], path: Path) -> None:
    """Guarda la carátula dentro del archivo descargado (si la hay).

    Prueba todas las imágenes del resultado: si una falla (404, CDN caído,
    formato ilegible) sigue con la siguiente en lugar de quedarse sin imagen.
    """
    from app.library.covers import embed_cover

    urls = _thumbnail_urls(info)
    if not urls:
        logger.info("La descarga no trajo carátula: %s", path.name)
        return
    for url in urls:
        try:
            payload = _image_payload(_fetch_bytes(url))
        except Exception as exc:  # noqa: BLE001 - la descarga ya está completa
            logger.debug("carátula no descargable (%s): %s", url, exc)
            continue
        if payload is None:
            continue
        data, mime = payload
        if embed_cover(path, data, mime):
            logger.info("Carátula incrustada en la descarga: %s", path.name)
            return
        logger.debug("el formato de audio no admite carátula: %s", path.name)
    logger.info("No se pudo incrustar carátula en %s", path.name)
