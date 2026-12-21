from __future__ import annotations

import html
import json
import logging
import re
import unicodedata
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QThread, Signal

logger = logging.getLogger(__name__)

USER_AGENT = "PyAmp/0.2.6 (+https://github.com/Danix13-glich/PyAmp)"
NETWORK_TIMEOUT_S = 12
ITUNES_URL = "https://itunes.apple.com/search"
DEEZER_URL = "https://api.deezer.com/search"


@dataclass(frozen=True)
class SongResult:

    title: str
    artist: str
    duration_ms: int
    link: str
    preview_url: str = ""
    popularity: int = 0


def _get_json(url: str) -> object:
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT_S) as response:
        return json.loads(response.read().decode("utf-8", errors="replace"))


def _read_exact(stream: object, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        chunk = stream.read(remaining)  # type: ignore[attr-defined]
        if not chunk:
            break
        chunks.append(bytes(chunk))
        remaining -= len(chunk)
    return b"".join(chunks)


def fetch_icy_title(url: str) -> str:
    stream_url = str(url).strip()
    if not stream_url:
        return ""
    request = urllib.request.Request(
        stream_url,
        headers={
            "User-Agent": USER_AGENT,
            "Icy-MetaData": "1",
            "Accept": "*/*",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT_S) as response:
            raw_interval = response.headers.get("icy-metaint")
            if not raw_interval:
                return ""
            interval = int(str(raw_interval).strip())
            if interval <= 0 or interval > 1_000_000:
                return ""
            for _ in range(6):
                _read_exact(response, interval)
                raw_length = _read_exact(response, 1)
                if not raw_length:
                    return ""
                length = raw_length[0] * 16
                if length <= 0:
                    continue
                payload = _read_exact(response, length)
                match = re.search(rb"StreamTitle='(.*?)';", payload, re.DOTALL)
                if match:
                    title = match.group(1).decode("utf-8", errors="replace")
                    title = title.replace("\x00", " ").strip()
                    if title and title.casefold() not in {
                        "unknown",
                        "unknown - unknown",
                        "no title",
                        "sin titulo",
                        "sin título",
                    }:
                        return title
    except Exception as exc:  # noqa: BLE001 - el directo puede no ser Icecast
        logger.info("No se pudieron leer metadatos ICY de %s: %s", stream_url, exc)
    return ""


def find_youtube_url(query: str) -> str:
    text = str(query).strip()
    if not text:
        return ""
    # yt-dlp va incluido en la app: se usa como módulo (no hace falta el
    # ejecutable externo, que en el AppImage no existe).
    try:
        from app.downloads import service as downloads

        for item in downloads.search(text, limit=1):
            url = str(item.get("url") or "").strip()
            if url.startswith(("https://www.youtube.com/", "https://youtu.be/")):
                return url
    except Exception as exc:  # noqa: BLE001 - se prueba la búsqueda directa
        logger.info("Búsqueda en YouTube con yt-dlp falló para %r: %s", text, exc)
    params = urllib.parse.urlencode({"search_query": text})
    search_url = f"https://www.youtube.com/results?{params}"
    try:
        request = urllib.request.Request(
            search_url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT_S) as response:
            page = response.read(2_000_000).decode("utf-8", errors="replace")
        match = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"', page)
        if match:
            return f"https://www.youtube.com/watch?v={match.group(1)}"
    except Exception as exc:  # noqa: BLE001 - YouTube puede cambiar su HTML
        logger.info("Búsqueda directa en YouTube falló para %r: %s", text, exc)
    return search_url


def _itunes_results(payload: object) -> list[SongResult]:
    if not isinstance(payload, dict):
        return []
    results = payload.get("results")
    if not isinstance(results, list):
        return []
    found: list[SongResult] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        title = str(item.get("trackName") or "").strip()
        artist = str(item.get("artistName") or "").strip()
        if not title or not artist:
            continue
        try:
            duration_ms = int(item.get("trackTimeMillis") or 0)
        except (TypeError, ValueError):
            duration_ms = 0
        found.append(
            SongResult(
                title,
                artist,
                duration_ms,
                str(item.get("trackViewUrl") or "").strip(),
                str(item.get("previewUrl") or "").strip(),
            )
        )
    return found


def _deezer_results(payload: object) -> list[SongResult]:
    if not isinstance(payload, dict):
        return []
    results = payload.get("data")
    if not isinstance(results, list):
        return []
    found: list[SongResult] = []
    for item in results:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        artist_data = item.get("artist")
        artist = str(artist_data.get("name") or "").strip() if isinstance(artist_data, dict) else ""
        if not title or not artist:
            continue
        try:
            duration_ms = int(float(item.get("duration") or 0) * 1000)
        except (TypeError, ValueError):
            duration_ms = 0
        try:
            popularity = int(item.get("rank") or 0)
        except (TypeError, ValueError):
            popularity = 0
        found.append(
            SongResult(
                title,
                artist,
                duration_ms,
                str(item.get("link") or "").strip(),
                str(item.get("preview") or "").strip(),
                popularity,
            )
        )
    return found


def _normalize_text(text: str) -> str:
    plain = unicodedata.normalize("NFKD", html.unescape(text))
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    plain = re.sub(r"[\W_]+", " ", plain.lower())
    return " ".join(plain.split())


def _query_variants(term: str) -> list[str]:
    text = html.unescape(str(term)).strip()
    text = re.sub(r"\s*[–—]\s*", " - ", text)
    if not text:
        return []
    variants = [text]
    no_brackets = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", text).strip()
    if no_brackets:
        variants.append(no_brackets)
    no_feat = re.sub(r"\s+(?:feat|ft|featuring)\b.*$", "", no_brackets or text, flags=re.I)
    if no_feat:
        variants.append(no_feat.strip())
    for source in (text, no_brackets, no_feat):
        if " - " in source:
            left, right = [part.strip() for part in source.split(" - ", 1)]
            if left and right:
                variants.append(f"{right} {left}")
                variants.append(f"{left} {right}")
    # «Artista - Título (Remastered 2011) - Emisora»: la última parte suele
    # ser ruido del directo; se prueba también sin el sufijo tras « - ».
    for source in (text, no_brackets):
        if source.count(" - ") >= 2:
            first, rest = source.split(" - ", 1)
            short = rest.rsplit(" - ", 1)[0].strip()
            if first and short:
                variants.append(f"{first} {short}")
                variants.append(f"{short} {first}")
    cleaned: list[str] = []
    for variant in variants:
        variant = " ".join(variant.split())
        if variant and variant.casefold() not in {item.casefold() for item in cleaned}:
            cleaned.append(variant)
    return cleaned


def _score(result: SongResult, query: str) -> int:
    """Porcentaje de tokens de la consulta presentes, con castigo por ruido.

    Así «Artista - Tema» casa aunque el resultado añada «Remastered», «feat»
    o el nombre del álbum, pero una sola palabra suelta no basta.
    """
    wanted = set(_normalize_text(query).split())
    got = set(_normalize_text(f"{result.artist} {result.title}").split())
    if not wanted or not got:
        return 0
    common = wanted & got
    if not common:
        return 0
    # F1 sobre tokens: exige que la consulta esté casi completa y evita que
    # un artista/título distintos con una palabra común pasen el filtro.
    return round(200 * len(common) / (len(wanted) + len(got)))


MATCH_THRESHOLD = 75


def _deezer_candidates(query: str) -> list[SongResult]:
    deezer_params = urllib.parse.urlencode({"q": query, "limit": "10"})
    try:
        return _deezer_results(_get_json(f"{DEEZER_URL}?{deezer_params}"))
    except Exception as exc:  # noqa: BLE001 - la red nunca debe tumbar la app
        logger.info("Búsqueda Deezer falló para %r: %s", query, exc)
        return []


def search_online_song(term: str) -> SongResult | None:
    variants = _query_variants(term)
    if not variants:
        return None
    best: SongResult | None = None
    best_score = -1
    best_popularity = -1
    for query in variants:
        candidates: list[SongResult] = []
        itunes_params = urllib.parse.urlencode(
            {"term": query, "media": "music", "entity": "song", "limit": "10"}
        )
        try:
            candidates.extend(_itunes_results(_get_json(f"{ITUNES_URL}?{itunes_params}")))
        except Exception as exc:  # noqa: BLE001 - se prueba el siguiente servicio
            logger.info("Búsqueda iTunes falló para %r: %s", query, exc)
        candidates.extend(_deezer_candidates(query))
        for candidate in candidates:
            score = _score(candidate, query)
            if (score, candidate.popularity) > (best_score, best_popularity):
                best = candidate
                best_score = score
                best_popularity = candidate.popularity
        if best_score >= 95:
            break
    if best is None or best_score < MATCH_THRESHOLD:
        return None
    youtube_url = find_youtube_url(f"{best.artist} {best.title}")
    return SongResult(
        best.title,
        best.artist,
        best.duration_ms,
        youtube_url,
        best.preview_url,
        best.popularity,
    )


class SongSearchWorker(QThread):

    found = Signal(object)  # SongResult
    failed = Signal(str)

    def __init__(self, term: str, parent: object | None = None, *, stream_url: str = "") -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self._term = term
        self._stream_url = stream_url

    def run(self) -> None:
        try:
            term = self._term.strip()
            icy_term = ""
            if self._stream_url:
                icy_term = fetch_icy_title(self._stream_url).strip()
            if not term:
                term = icy_term
            result = search_online_song(term) if term else None
            if result is None and icy_term and icy_term.casefold() != term.casefold():
                result = search_online_song(icy_term)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Búsqueda de canción falló: %s", exc)
            self.failed.emit(str(exc))
            return
        if result is None:
            self.failed.emit("")
        else:
            logger.info("Canción encontrada: %s — %s", result.title, result.artist)
            self.found.emit(result)


class SongDownloadWorker(QThread):

    progress = Signal(int)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, result: SongResult, folder: Path, parent: object | None = None) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self._result = result
        self._folder = Path(folder)

    def run(self) -> None:
        query = f"{self._result.artist} {self._result.title}".strip()
        target_url = str(self._result.link or "").strip()
        # Si la búsqueda no dio un vídeo concreto, yt-dlp busca directamente.
        if not target_url or "/results?" in target_url:
            target_url = f"ytsearch1:{query}"
        try:
            from app.downloads import service

            path = service.download(
                target_url,
                self._folder,
                "m4a",
                progress_cb=self.progress.emit,
            )
        except Exception as exc:  # noqa: BLE001 - red, yt-dlp, disco...
            logger.warning("Descarga de %r falló: %s", query, exc)
            self.failed.emit(str(exc))
            return
        logger.info("Canción descargada: %s", path)
        self.finished_ok.emit(path)
