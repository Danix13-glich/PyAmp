from __future__ import annotations

from datetime import datetime

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QMessageBox,
    QPushButton,
    QToolButton,
)

from app.ui.history_window import (
    MEDAL_COLORS,
    NOT_READY_TEXT,
    HistoryWindow,
    format_countdown,
    next_ready_moment,
)


def _qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_history_window_shows_placeholder_when_not_ready() -> None:
    _qapp()
    window = HistoryWindow([{"path": "/m/a.mp3", "count": 4, "title": "A", "artist": "B"}])
    texts = [label.text() for label in window.findChildren(QLabel)]
    assert NOT_READY_TEXT in texts
    assert window.findChildren(QFrame, "historyRow") == []


def test_history_window_paints_medals_for_top_three() -> None:
    _qapp()
    entries = [
        {"path": "/m/1.mp3", "count": 9, "title": "Uno", "artist": "A"},
        {"path": "/m/2.mp3", "count": 5, "title": "Dos", "artist": "B"},
        {"path": "/m/3.mp3", "count": 3, "title": "Tres", "artist": "C"},
        {"path": "/m/4.mp3", "count": 1, "title": "Cuatro", "artist": "D"},
    ]
    window = HistoryWindow(entries, ready=True)

    rows = window.findChildren(QFrame, "historyRow")
    assert len(rows) == 4
    styles = [row.styleSheet() for row in rows]
    assert MEDAL_COLORS[0] in styles[0]
    assert MEDAL_COLORS[1] in styles[1]
    assert MEDAL_COLORS[2] in styles[2]
    assert MEDAL_COLORS[0] not in styles[3]


def test_history_window_title_falls_back_to_filename() -> None:
    _qapp()
    window = HistoryWindow(
        [{"path": "/m/mi-tema.mp3", "count": 2, "title": None, "artist": None}], ready=True
    )
    texts = " ".join(label.text() for label in window.findChildren(QLabel))
    assert "mi-tema" in texts
    assert "Artista desconocido" in texts


def test_history_window_searches_tab_allows_delete() -> None:
    _qapp()
    window = HistoryWindow(
        [],
        searches=[
            {
                "id": 7,
                "title": "Canción",
                "artist": "Artista",
                "duration_ms": 125000,
                "link": "https://example.com/tema",
            }
        ],
    )
    texts = " ".join(label.text() for label in window.findChildren(QLabel))
    assert "Canciones buscadas:" in texts
    assert "Canción" in texts
    assert "2:05" in texts
    received: list[int] = []
    window.delete_requested.connect(received.append)

    delete = next(
        button
        for button in window.findChildren(QToolButton)
        if button.toolTip() == "Eliminar esta búsqueda"
    )
    delete.click()
    QTest.qWait(10)

    assert received == [7]
    assert "Todavía no hay canciones buscadas." in " ".join(
        label.text() for label in window.findChildren(QLabel)
    )


def test_history_window_convierte_enlaces_antiguos_de_apple_a_youtube() -> None:
    _qapp()
    window = HistoryWindow(
        [],
        searches=[
            {
                "id": 9,
                "title": "Canción",
                "artist": "Artista",
                "duration_ms": 1000,
                "link": "https://music.apple.com/es/album/cancion",
            }
        ],
    )
    texts = " ".join(label.text() for label in window.findChildren(QLabel))
    assert "youtube.com/results" in texts
    assert "music.apple.com" not in texts


# ------------------------------------------------- cuenta atrás y secciones
def test_format_countdown_uses_dd_hh_mm_ss() -> None:
    assert format_countdown(0) == "00:00:00:00"
    assert format_countdown(61) == "00:00:01:01"
    assert format_countdown(90061) == "01:01:01:01"


def test_next_ready_moment_is_the_first_of_next_month() -> None:
    assert next_ready_moment(datetime(2026, 11, 11)) == datetime(2026, 12, 1)
    assert next_ready_moment(datetime(2026, 11, 30, 23, 59)) == datetime(2026, 12, 1)
    assert next_ready_moment(datetime(2026, 12, 31)) == datetime(2027, 1, 1)
    assert next_ready_moment(datetime(2026, 1, 1)) == datetime(2026, 2, 1)


def test_history_window_shows_countdown_when_not_ready() -> None:
    _qapp()
    window = HistoryWindow([])

    texts = [label.text() for label in window.findChildren(QLabel)]
    assert NOT_READY_TEXT in texts
    countdown = next(text for text in texts if text.startswith("Estará listo en "))
    # DD:HH:MM:SS (sin espacios) y con la fecha futura ya calculada.
    assert len(countdown.rsplit(" ", 1)[-1]) == 11
    assert countdown.rsplit(" ", 1)[-1].count(":") == 3
    window.done(0)


def test_history_window_botones_por_pestaña() -> None:
    """Cada pestaña muestra solo sus botones, en la misma zona de abajo."""
    _qapp()
    window = HistoryWindow(
        [{"path": "/m/a.mp3", "count": 3, "title": "A", "artist": "B"}],
        ready=True,
        searches=[{"id": 1, "title": "Tema", "artist": "Autor", "duration_ms": 1000}],
        downloads=[
            {
                "id": 3,
                "path": "/m/baja.mp3",
                "title": "Baja",
                "artist": "Autor",
                "source": "downloads",
                "downloaded_at": "2026-11-11 10:00:00",
            }
        ],
    )

    # «Más escuchadas»: Borrar, Compartir y Descargar (nada de navegación).
    assert not window._button_clear_history.isHidden()  # noqa: SLF001 - tests
    assert not window._button_share.isHidden()  # noqa: SLF001 - tests
    assert not window._button_export.isHidden()  # noqa: SLF001 - tests
    assert window._button_clear_searches.isHidden()  # noqa: SLF001 - tests
    assert window._button_clear_downloads.isHidden()  # noqa: SLF001 - tests
    buttons = {button.text() for button in window.findChildren(QPushButton)}
    assert "Ver búsquedas" not in buttons
    assert "Ver descargas" not in buttons
    assert {"Borrar", "Compartir", "Descargar", "Cerrar"} <= buttons

    # «Búsquedas»: solo su borrador masivo (misma zona).
    window._tabs.setCurrentIndex(window._index_searches)  # noqa: SLF001 - tests
    assert not window._button_clear_searches.isHidden()  # noqa: SLF001 - tests
    assert window._button_clear_history.isHidden()  # noqa: SLF001 - tests
    assert window._button_clear_downloads.isHidden()  # noqa: SLF001 - tests

    # «Descargas»: solo su borrador masivo.
    window._tabs.setCurrentIndex(window._index_downloads)  # noqa: SLF001 - tests
    assert not window._button_clear_downloads.isHidden()  # noqa: SLF001 - tests
    assert window._button_clear_searches.isHidden()  # noqa: SLF001 - tests
    assert window._button_clear_history.isHidden()  # noqa: SLF001 - tests
    window.done(0)


def test_history_window_borra_el_ranking_con_borrar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _qapp()
    window = HistoryWindow(
        [{"path": "/m/a.mp3", "count": 3, "title": "A", "artist": "B"}], ready=True
    )
    monkeypatch.setattr(
        QMessageBox,
        "question",
        staticmethod(lambda *args, **kwargs: QMessageBox.StandardButton.Yes),
    )
    received: list[str] = []
    window.clear_history_requested.connect(lambda: received.append("clear"))

    window._button_clear_history.click()  # noqa: SLF001 - tests
    QTest.qWait(20)

    assert received == ["clear"]
    texts = " ".join(label.text() for label in window.findChildren(QLabel))
    assert "Todavía no hay canciones escuchadas." in texts
    assert window.findChildren(QFrame, "historyRow") == []
    window.done(0)


def test_history_window_deletes_download_entry() -> None:
    _qapp()
    window = HistoryWindow(
        [],
        downloads=[
            {
                "id": 12,
                "path": "/m/una.mp3",
                "title": "Una",
                "artist": "Autor",
                "source": "search",
                "downloaded_at": "2026-11-11 09:00:00",
            }
        ],
    )
    received: list[int] = []
    window.delete_download_requested.connect(received.append)

    delete = next(
        button
        for button in window.findChildren(QToolButton)
        if button.toolTip() == "Eliminar esta descarga del historial"
    )
    delete.click()
    QTest.qWait(10)

    assert received == [12]
    assert "Todavía no hay descargas." in " ".join(
        label.text() for label in window.findChildren(QLabel)
    )
    window.done(0)
