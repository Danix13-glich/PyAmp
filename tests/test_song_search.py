from __future__ import annotations

from pathlib import Path

import pytest

from app.radio import song_search


def test_find_youtube_url_uses_yt_dlp(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.downloads import service

    calls: list[tuple[str, int]] = []

    def fake_search(query: str, limit: int = 10) -> list[dict[str, object]]:
        calls.append((query, limit))
        return [{"url": "https://www.youtube.com/watch?v=abc123XYZ98"}]

    monkeypatch.setattr(service, "search", fake_search)

    assert (
        song_search.find_youtube_url("Artista Canción")
        == "https://www.youtube.com/watch?v=abc123XYZ98"
    )
    assert calls and calls[0][0] == "Artista Canción"
    assert calls[0][1] == 1


def test_find_youtube_url_falls_back_to_youtube_search(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.downloads import service

    monkeypatch.setattr(
        service,
        "search",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("sin red")),
    )
    monkeypatch.setattr(
        song_search.urllib.request,
        "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("sin red")),
    )

    url = song_search.find_youtube_url("Artista Canción")

    assert url.startswith("https://www.youtube.com/results?")
    assert "search_query=Artista" in url


def test_song_download_worker_usa_yt_dlp_incluido(
    monkeypatch: pytest.MonkeyPatch, qapp: object, tmp_path: Path
) -> None:
    from app.downloads import service
    from app.radio.song_search import SongDownloadWorker, SongResult

    destino = tmp_path / "cancion.m4a"
    destino.write_bytes(b"audio")
    llamada: dict[str, object] = {}

    def fake_download(
        url: str,
        folder: str | Path,
        fmt: str = "m4a",
        progress_cb: object = None,
        filename: str = "",
    ) -> str:
        llamada.update(url=url, folder=Path(folder), fmt=fmt)
        return str(destino)

    monkeypatch.setattr(service, "download", fake_download)
    result = SongResult("Canción", "Artista", 0, "https://youtu.be/abc123XYZ98")
    worker = SongDownloadWorker(result, tmp_path)
    recibido: list[str] = []
    worker.finished_ok.connect(recibido.append)

    worker.run()

    assert recibido == [str(destino)]
    assert llamada["fmt"] == "m4a"
    assert str(llamada["url"]).startswith("https://youtu.be/")


def test_search_online_song_devuelve_enlace_de_youtube(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        song_search,
        "_get_json",
        lambda url: {
            "results": [
                {
                    "trackName": "Canción",
                    "artistName": "Artista",
                    "trackTimeMillis": 180000,
                    "trackViewUrl": "https://music.apple.com/apple",
                    "previewUrl": "https://preview",
                }
            ]
        },
    )
    monkeypatch.setattr(
        song_search,
        "find_youtube_url",
        lambda query: "https://www.youtube.com/watch?v=youtube123",
    )

    result = song_search.search_online_song("Artista Canción")

    assert result is not None
    assert result.link == "https://www.youtube.com/watch?v=youtube123"
    assert "apple" not in result.link
