from __future__ import annotations

import base64
import hashlib
import logging
from pathlib import Path
from typing import Any

import mutagen

from app.utils.paths import COVERS_DIR

logger = logging.getLogger(__name__)


class CoverError(Exception):
    pass


def _best_picture(pictures: Any) -> Any | None:
    """Prefiere la portada frontal (type 3) y, si hay varias, la de más tamaño."""
    items = [pic for pic in (pictures or []) if getattr(pic, "data", None)]
    if not items:
        return None
    return max(
        items,
        key=lambda pic: (
            getattr(pic, "type", 3) == 3,
            len(bytes(getattr(pic, "data", b""))),
        ),
    )


def _cover_bytes(audio: Any) -> tuple[bytes, str] | None:
    tags = audio.tags
    if tags is None:
        return None

    # ID3 (MP3, WAV, AIFF): APIC
    getall = getattr(tags, "getall", None)
    if callable(getall):
        try:
            pictures = getall("APIC")
        except Exception:  # noqa: BLE001 - IDs de tag malformados
            pictures = []
        pic = _best_picture(pictures)
        if pic is not None:
            return bytes(pic.data), str(pic.mime or "image/jpeg")

    # FLAC / Ogg (Vorbis): lista de pictures o metadata_block_picture base64
    pictures = getattr(tags, "pictures", None)
    pic = _best_picture(pictures)
    if pic is not None:
        return bytes(pic.data), str(getattr(pic, "mime", "") or "image/jpeg")

    try:
        block = tags.get("metadata_block_picture") if hasattr(tags, "get") else None
    except Exception:  # noqa: BLE001
        block = None
    if block:
        raw_value = block[0] if isinstance(block, (list, tuple)) and block else block
        if isinstance(raw_value, bytes):
            raw = raw_value
        else:
            raw = str(raw_value).encode("ascii", errors="ignore")
        if raw:
            try:
                from mutagen.flac import Picture

                pic = Picture(base64.b64decode(raw))
                if pic.data:
                    return bytes(pic.data), str(pic.mime or "image/jpeg")
            except Exception as exc:  # noqa: BLE001
                logger.debug("metadata_block_picture ilegible: %s", exc)

    # MP4/M4A: covr (JPEG o PNG según primer byte)
    try:
        cover = tags.get("covr") if hasattr(tags, "get") else None
    except Exception:  # noqa: BLE001
        cover = None
    if cover:
        data = bytes(cover[0])
        if data:
            mime = "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"
            return data, mime

    # APEv2 / WavPack / Monkey's Audio: Cover Art (Front) = "nombre\0bytes".
    if hasattr(tags, "get"):
        for key in ("Cover Art (Front)", "cover art (front)", "Cover Art"):
            try:
                value = tags.get(key)
            except Exception:  # noqa: BLE001
                value = None
            if not value:
                continue
            entries = value if isinstance(value, (list, tuple)) else [value]
            for entry in entries:
                raw_value = getattr(entry, "value", entry)
                if raw_value is None:
                    continue
                raw = bytes(raw_value)
                if b"\x00" in raw:
                    raw = raw.split(b"\x00", 1)[1]
                if raw:
                    mime = "image/png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"
                    return raw, mime

    return None


_SIDECAR_NAMES = {
    "cover",
    "folder",
    "front",
    "album",
    "albumart",
    "albumartsmall",
    "artwork",
    "portada",
    "caratula",
    "caratula frontal",
    "portada frontal",
}
_IMAGE_SUFFIXES = {
    ".jpg",
    ".jpeg",
    ".jfif",
    ".png",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".gif",
    ".avif",
}
_IMAGE_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".jfif": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".gif": "image/gif",
    ".avif": "image/avif",
}
_COVER_WORDS = (
    "cover",
    "folder",
    "front",
    "portada",
    "caratula",
    "artwork",
    "albumart",
    "album",
)


def _normalize_stem(stem: str) -> str:
    return " ".join("".join(char if char.isalnum() else " " for char in stem.lower()).split())


def _sidecar_cover(file_path: Path) -> tuple[bytes, str] | None:
    """Busca una imagen de carátula junto al audio (cover.jpg, folder.png…)."""
    folder = file_path.parent
    audio_stem = _normalize_stem(file_path.stem)
    known_names = {_normalize_stem(name) for name in _SIDECAR_NAMES}

    def images_in(directory: Path) -> list[Path]:
        try:
            return [
                entry
                for entry in directory.iterdir()
                if entry.is_file() and entry.suffix.lower() in _IMAGE_SUFFIXES
            ]
        except OSError:
            return []

    def is_cover_name(stem: str) -> bool:
        return stem in known_names or any(
            stem == word or stem.startswith(f"{word} ") or stem.startswith(f"{word}_")
            for word in _COVER_WORDS
        )

    def read_image(candidate: Path) -> tuple[bytes, str] | None:
        try:
            data = candidate.read_bytes()
        except OSError as exc:
            logger.debug("No se pudo leer la carátula %s: %s", candidate.name, exc)
            return None
        if not data:
            return None
        return data, _IMAGE_MIME.get(candidate.suffix.lower(), "image/jpeg")

    images = images_in(folder)
    candidates = [
        entry
        for entry in images
        if is_cover_name(_normalize_stem(entry.stem)) or _normalize_stem(entry.stem) == audio_stem
    ]
    if not candidates and len(images) == 1:
        candidates = images
    if candidates:
        candidates.sort(
            key=lambda entry: (
                _normalize_stem(entry.stem) != audio_stem,
                _normalize_stem(entry.stem) != "cover",
                _normalize_stem(entry.stem) not in known_names,
                entry.name.lower(),
            )
        )
        for candidate in candidates:
            found = read_image(candidate)
            if found is not None:
                return found

    # Algunas bibliotecas guardan «Artist/Album/track.mp3» y la carátula en
    # la carpeta del artista (Artist/cover.jpg). Solo se acepta un nombre
    # inequívoco para no coger la foto de otro álbum.
    parent = folder.parent
    if parent != folder:
        parent_covers = [
            entry
            for entry in images_in(parent)
            if _normalize_stem(entry.stem) in {"cover", "folder", "front", "portada", "caratula"}
        ]
        if len(parent_covers) == 1:
            return read_image(parent_covers[0])
    return None


def extract_cover(path: str | Path, dest_dir: str | Path | None = None) -> str | None:
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise CoverError(f"Archivo no encontrado: {path}")

    destination = Path(dest_dir) if dest_dir else COVERS_DIR
    destination.mkdir(parents=True, exist_ok=True)

    found: tuple[bytes, str] | None = None
    try:
        audio = mutagen.File(str(file_path))
    except Exception as exc:  # noqa: BLE001
        logger.debug("extract_cover: mutagen falló en %s: %s", file_path.name, exc)
        audio = None
    if audio is not None:
        found = _cover_bytes(audio)
    if found is None:
        found = _sidecar_cover(file_path)
    if found is None:
        return None
    data, mime = found
    extension = {
        "image/png": "png",
        "image/webp": "webp",
        "image/bmp": "bmp",
        "image/tiff": "tif",
        "image/gif": "gif",
        "image/avif": "avif",
    }.get(mime.lower().split(";", 1)[0].strip(), "jpg")
    digest = hashlib.sha1(str(file_path.resolve()).encode("utf-8")).hexdigest()[:16]
    target = destination / f"{digest}.{extension}"
    if target.is_file():
        return str(target)
    try:
        target.write_bytes(data)
    except OSError as exc:
        logger.warning("No se pudo guardar la carátula: %s", exc)
        return None
    logger.info("Carátula extraída: %s", target.name)
    return str(target)


def embed_cover(path: str | Path, data: bytes, mime: str = "image/jpeg") -> bool:
    """Inserta ``data`` como carátula en el archivo de audio.

    Soporta MP3/WAV/AIFF (ID3 APIC), MP4/M4A (covr), FLAC (pictures) y
    Ogg (metadata_block_picture). Devuelve ``False`` si el formato no
    admite imágenes o si algo falla: nunca rompe la descarga.
    """
    file_path = Path(path).expanduser()
    if not data or not file_path.is_file():
        return False
    try:
        audio = mutagen.File(str(file_path))
    except Exception as exc:  # noqa: BLE001 - tags corruptos
        logger.debug("embed_cover: mutagen falló en %s: %s", file_path.name, exc)
        return False
    if audio is None:
        return False
    try:
        return _write_cover(audio, data, mime)
    except Exception as exc:  # noqa: BLE001 - formato sin soporte de imágenes
        logger.debug("embed_cover: sin soporte en %s: %s", file_path.name, exc)
        return False


def _write_cover(audio: Any, data: bytes, mime: str) -> bool:
    from mutagen.flac import FLAC, Picture
    from mutagen.id3 import APIC, ID3
    from mutagen.mp4 import MP4, MP4Cover

    # FLAC: pictures nativos.
    if isinstance(audio, FLAC):
        audio.clear_pictures()
        picture = Picture()
        picture.data = data
        picture.mime = mime
        picture.type = 3  # portada frontal
        picture.desc = "Cover"
        audio.add_picture(picture)
        audio.save()
        return True

    # MP4 / M4A: «covr».
    if isinstance(audio, MP4):
        if audio.tags is None:
            audio.add_tags()
        imageformat = MP4Cover.FORMAT_PNG if "png" in mime.lower() else MP4Cover.FORMAT_JPEG
        audio.tags["covr"] = [MP4Cover(data, imageformat=imageformat)]  # type: ignore[index]
        audio.save()
        return True

    # El resto (MP3, WAV, AIFF…) usan ID3; Ogg usa un dict de claves.
    tags = audio.tags
    if tags is None:
        try:
            audio.add_tags()
        except Exception:  # noqa: BLE001 - contenedor sin etiquetas
            return False
        tags = audio.tags
    if tags is None:
        return False

    # ID3 (MP3, WAV, AIFF): APIC.
    if isinstance(tags, ID3) or hasattr(tags, "getall"):
        tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=data))  # type: ignore[union-attr]
        audio.save()
        return True

    # Ogg Vorbis / Ogg FLAC: metadata_block_picture en base64.
    if hasattr(tags, "keys"):
        import base64

        picture = Picture()
        picture.data = data
        picture.mime = mime
        picture.type = 3
        picture.desc = "Cover"
        encoded = base64.b64encode(picture.write()).decode("ascii")
        tags["metadata_block_picture"] = [encoded]  # type: ignore[index]
        audio.save()
        return True

    return False
