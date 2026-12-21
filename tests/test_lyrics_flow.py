from __future__ import annotations

from types import SimpleNamespace

from app.library.models import Track
from app.ui.main_window import MainWindow


def test_track_change_does_not_search_lyrics_automatically() -> None:
    calls: list[tuple[str, Track]] = []
    fake = SimpleNamespace(
        _show_track=lambda track: calls.append(("show", track)),
        _ensure_online_lyrics=lambda track: calls.append(("lyrics", track)),
    )
    track = Track(path="/tmp/cancion.mp3", title="Canción")

    MainWindow._on_track_changed(fake, track)  # type: ignore[arg-type]

    assert calls == [("show", track)]
