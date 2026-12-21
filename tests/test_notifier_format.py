from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.notifications.notifier import (
    UNKNOWN_ARTIST_TEXT,
    format_track_notification,
)


def _track(**kwargs: object) -> SimpleNamespace:
    base = {"title": "Song Title", "artist": "The Artist", "path": "/music/song.mp3"}
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_format_returns_app_name_pyamp() -> None:
    app_name, _title, _body = format_track_notification(_track())
    assert app_name == "PyAmp"


def test_format_returns_title_and_artist() -> None:
    _app, title, body = format_track_notification(_track())
    assert title == "Song Title"
    assert body == "The Artist"


def test_format_unknown_artist_shows_desconocido() -> None:
    _app, _title, body = format_track_notification(_track(artist=None))
    assert body == UNKNOWN_ARTIST_TEXT
    assert body == "Artista desconocido"


def test_format_blank_artist_shows_desconocido() -> None:
    _app, _title, body = format_track_notification(_track(artist="   "))
    assert body == "Artista desconocido"


def test_format_generic_unknown_marker_shows_desconocido() -> None:
    _app, _title, body = format_track_notification(_track(artist="Unknown Artist"))
    assert body == "Artista desconocido"


def test_format_missing_title_falls_back_to_filename() -> None:
    _app, title, _body = format_track_notification(
        _track(title=None, path="/music/Mi Cancion Bonita.mp3")
    )
    assert title == "Mi Cancion Bonita"


def test_format_missing_title_and_path_shows_sin_titulo() -> None:
    _app, title, _body = format_track_notification(_track(title=None, path=None))
    assert title == "Sin título"


def test_format_accepts_dict_track() -> None:
    app_name, title, body = format_track_notification(
        {"title": "Dict Song", "artist": "Dict Artist", "path": "/a/b.mp3"}
    )
    assert app_name == "PyAmp"
    assert title == "Dict Song"
    assert body == "Dict Artist"


def test_format_is_stable_three_tuple() -> None:
    result = format_track_notification(_track())
    assert isinstance(result, tuple)
    assert len(result) == 3
    assert all(isinstance(part, str) and part for part in result)


def test_image_data_uses_list_para_el_struct_dbus(tmp_path) -> None:
    pytest.importorskip("dbus_next")
    from dbus_next import Variant
    from PySide6.QtGui import QImage

    from app.notifications.linux_notifier import _image_data

    image = QImage(4, 4, QImage.Format.Format_RGB32)
    image.fill(0xFF0000)
    path = tmp_path / "cover.png"
    assert image.save(str(path))

    data = _image_data(str(path))
    assert isinstance(data, list)
    # No debe lanzar: dbus-next exige list para el STRUCT (iiibiiay).
    Variant("(iiibiiay)", data)


def test_notify_reset_se_envia_aunque_estuviera_desactivado() -> None:
    from app.notifications.notifier import Notifier

    class FakeBackend:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str, str]] = []

        def notify(
            self,
            app_name: str,
            title: str,
            body: str,
            timeout_ms: int,
            image_path: str | None,
        ) -> None:
            self.calls.append((app_name, title, body))

    notifier = Notifier.__new__(Notifier)
    notifier.timeout_ms = 5000
    notifier.enabled = False
    notifier._backend_name = "fake"  # noqa: SLF001 - test
    notifier._backend = FakeBackend()  # noqa: SLF001 - test

    notifier.notify_reset()

    assert notifier._backend.calls == [  # noqa: SLF001 - test
        ("PyAmp", "PyAmp se ha restablecido", "Abre de nuevo PyAmp para continuar.")
    ]


def test_notifier_inicializa_backend_solo_al_primer_uso(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.notifications import notifier as module

    calls: list[str] = []

    def fake_init(self: object) -> None:
        calls.append("init")
        self._backend = None  # type: ignore[attr-defined]  # noqa: SLF001 - test
        self._backend_name = "none"  # type: ignore[attr-defined]  # noqa: SLF001 - test

    monkeypatch.setattr(module.Notifier, "_init_backend", fake_init)
    notifier = module.Notifier(enabled=True)

    assert calls == []
    assert notifier.backend_name == "none"
    assert calls == ["init"]
