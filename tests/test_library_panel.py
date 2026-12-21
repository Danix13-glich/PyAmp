from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QHeaderView

from app.core.player import Player
from app.core.settings import (
    MEDIA_SHORTCUT_DEFAULTS,
    SHORTCUT_DEFAULTS,
    Settings,
    get_settings,
)
from app.library.database import LibraryDatabase
from app.library.models import Album, Track
from app.lyrics.online import OnlineLyrics
from app.ui.cover_widget import CoverLabel
from app.ui.library_panel import (
    NO_ALBUM_LABEL,
    NO_ARTIST_LABEL,
    ROLE_TRACK,
    LibraryPanel,
)
from app.ui.lyrics_window import LyricsWindow, find_lrc_path, parse_lrc
from app.ui.settings_dialog import SettingsDialog
from app.ui.songs_table import (
    COLUMN_ARTIST,
    COLUMN_DURATION,
    COLUMN_FAVORITE,
    COLUMN_NAME,
    DURATION_WIDTH,
    FAVORITE_WIDTH,
    MIN_ARTIST_WIDTH,
    MIN_NAME_WIDTH,
    SongsTable,
)
from app.ui.spectrum_widget import BAR_COUNT, CHUNK_FRAMES, SpectrumWidget


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture()
def db(tmp_path: Path) -> LibraryDatabase:
    database = LibraryDatabase(tmp_path / "library.db")
    database.upsert_track(
        Track(
            path=str(tmp_path / "uno.wav"),
            title="Uno",
            artist="Alfa",
            album="Disco",
            year="2024",
            duration_ms=90_000,
            track_no=1,
        )
    )
    database.upsert_track(
        Track(
            path=str(tmp_path / "dos.wav"),
            title="Dos",
            artist="Alfa",
            album="Disco",
            duration_ms=120_000,
            track_no=2,
        )
    )
    database.upsert_track(Track(path=str(tmp_path / "suelta.wav"), title="Suelta"))
    yield database
    database.close()


@pytest.fixture()
def panel(qapp: QApplication, db: LibraryDatabase) -> LibraryPanel:
    widget = LibraryPanel(db)
    widget.refresh()
    return widget


def _top_item(panel: LibraryPanel, text: str):
    tree = panel.tree
    for index in range(tree.topLevelItemCount()):
        item = tree.topLevelItem(index)
        if item is not None and item.text(0) == text:
            return item
    raise AssertionError(f"nodo superior no encontrado: {text!r}")


def _child_item(parent, text: str):
    for index in range(parent.childCount()):
        child = parent.child(index)
        if child is not None and child.text(0) == text:
            return child
    raise AssertionError(f"hijo no encontrado: {text!r}")


# ------------------------------------------------------------------- árbol
def test_refresh_populates_artists_and_bucket(panel: LibraryPanel) -> None:
    _top_item(panel, "Alfa")
    _top_item(panel, NO_ARTIST_LABEL)
    assert "3 pistas" in panel._stats_label.text()  # noqa: SLF001 - tests


def test_duet_artist_splits_into_individual_artists(qapp: QApplication, tmp_path: Path) -> None:
    database = LibraryDatabase(tmp_path / "dueto.db")
    try:
        database.upsert_track(
            Track(path=str(tmp_path / "solo.wav"), title="Solo", artist="Bad Bunny", album="Solo")
        )
        database.upsert_track(
            Track(
                path=str(tmp_path / "dueto.wav"),
                title="Dueto",
                artist="Bad Bunny, Becky G",
                album="Dueto",
            )
        )
        panel = LibraryPanel(database)
        panel.refresh()

        bad = _top_item(panel, "Bad Bunny")
        _top_item(panel, "Becky G")  # el colaborador es su propio artista
        top_texts = [
            panel.tree.topLevelItem(index).text(0)
            for index in range(panel.tree.topLevelItemCount())
        ]
        assert "Bad Bunny, Becky G" not in top_texts

        bad.setExpanded(True)
        child_texts = [bad.child(index).text(0) for index in range(bad.childCount())]
        assert "Solo" in child_texts and "Dueto" in child_texts
    finally:
        database.close()


def test_artist_is_lazy_until_expanded(panel: LibraryPanel) -> None:
    artist = _top_item(panel, "Alfa")
    # Antes de expandir: solo el marcador perezoso.
    assert artist.childCount() == 1
    dummy = artist.child(0)
    assert dummy is not None and dummy.isDisabled()

    artist.setExpanded(True)

    # Tras expandir: álbum + bucket «(Sin álbum)» no aparece (todo con álbum).
    _child_item(artist, "Disco (2024)")
    texts = [artist.child(i).text(0) for i in range(artist.childCount())]
    assert NO_ALBUM_LABEL not in texts


def test_album_expand_lists_tracks_with_duration(panel: LibraryPanel) -> None:
    artist = _top_item(panel, "Alfa")
    artist.setExpanded(True)
    album = _child_item(artist, "Disco (2024)")
    assert album.childCount() == 1  # perezoso

    album.setExpanded(True)

    first = album.child(0)
    second = album.child(1)
    assert first is not None and second is not None
    assert first.text(0) == "1. Uno"
    assert first.text(1) == "1:30"
    assert second.text(0) == "2. Dos"
    assert second.text(1) == "2:00"
    track = first.data(0, ROLE_TRACK)
    assert isinstance(track, Track) and track.title == "Uno"


def test_artistless_bucket_shows_orphan_tracks(panel: LibraryPanel) -> None:
    bucket = _top_item(panel, NO_ARTIST_LABEL)
    bucket.setExpanded(True)
    no_album = _child_item(bucket, NO_ALBUM_LABEL)
    no_album.setExpanded(True)
    assert no_album.childCount() == 1
    assert no_album.child(0).text(0) == "Suelta"


# ----------------------------------------------------------------- búsqueda
def test_search_shows_flat_results(panel: LibraryPanel) -> None:
    panel.search("Dos")
    tree = panel.tree
    assert tree.topLevelItemCount() == 1
    item = tree.topLevelItem(0)
    assert item is not None
    assert item.text(0) == "Dos — Alfa"
    assert isinstance(item.data(0, ROLE_TRACK), Track)

    panel.search("")  # limpiar vuelve al árbol
    assert tree.topLevelItemCount() == 2


# ------------------------------------------------------------------ acciones
def test_track_activation_emits_album_context(panel: LibraryPanel, db: LibraryDatabase) -> None:
    artist = _top_item(panel, "Alfa")
    artist.setExpanded(True)
    album = _child_item(artist, "Disco (2024)")
    album.setExpanded(True)
    first = album.child(0)

    received: list[tuple[Track, list[Track]]] = []
    panel.track_activated.connect(lambda t, c: received.append((t, c)))

    panel.tree.itemActivated.emit(first, 0)

    assert len(received) == 1
    track, context = received[0]
    assert track.title == "Uno"
    assert [t.title for t in context] == ["Uno", "Dos"]


def test_activating_non_track_emits_nothing(panel: LibraryPanel) -> None:
    artist = _top_item(panel, "Alfa")
    received: list[tuple[Track, list[Track]]] = []
    panel.track_activated.connect(lambda t, c: received.append((t, c)))

    panel.tree.itemActivated.emit(artist, 0)

    assert received == []


def test_selection_emits_track_album_and_none(panel: LibraryPanel) -> None:
    selections: list[object] = []
    panel.selection_changed.connect(selections.append)

    artist = _top_item(panel, "Alfa")
    artist.setExpanded(True)
    album = _child_item(artist, "Disco (2024)")

    album.setSelected(True)
    assert isinstance(selections[-1], Album)
    assert selections[-1].title == "Disco"  # type: ignore[union-attr]

    panel.tree.clearSelection()  # selección simple: como en el uso real
    album.setExpanded(True)
    track_item = album.child(0)
    track_item.setSelected(True)
    assert isinstance(selections[-1], Track)
    assert selections[-1].title == "Uno"  # type: ignore[union-attr]

    panel.tree.clearSelection()
    assert selections[-1] is None


# ------------------------------------------------------------------ carátula
def test_cover_label_placeholder_and_load(qapp: QApplication, tmp_path: Path) -> None:
    label = CoverLabel()
    assert label.width() == 64 and label.height() == 64
    assert not label.pixmap().isNull()
    assert "border: none" in label.styleSheet()
    assert label.text() == ""

    from PySide6.QtGui import QPixmap

    image = QPixmap(32, 32)
    image.fill()
    cover_path = tmp_path / "cover.png"
    assert image.save(str(cover_path))

    label.set_cover(cover_path)
    assert label.text() == ""
    assert not label.pixmap().isNull()

    label.set_cover(None)
    assert label.text() == ""
    assert not label.pixmap().isNull()
    label.set_cover(tmp_path / "no-existe.png")
    assert label.text() == ""
    assert not label.pixmap().isNull()


# ---------------------------------------------------------- replace_playlist
def test_replace_playlist_swaps_context(qapp: QApplication) -> None:
    player = Player(settings=get_settings())
    try:
        tracks = [Track(path=f"/m/{index}.wav") for index in range(1, 4)]

        result = player.replace_playlist(tracks, 1)

        assert isinstance(result, bool)
        assert len(player.playlist) == 3
        assert player.playlist.current_index == 1
        current = player.playlist.current()
        assert current is not None and current.path == "/m/2.wav"

        # Índice fuera de rango → recortado al último.
        player.replace_playlist(tracks, 99)
        assert player.playlist.current_index == 2

        # Lista vacía → False (y no toca la playlist anterior).
        assert player.replace_playlist([]) is False
        assert len(player.playlist) == 3
    finally:
        player.shutdown()


# ---------------------------------------------------- vista Canciones
@pytest.fixture()
def songs(qapp: QApplication, db: LibraryDatabase) -> SongsTable:
    widget = SongsTable(db)
    widget.refresh()
    return widget


def test_songs_table_columns_and_rows(songs: SongsTable) -> None:
    model = songs.model
    assert model.columnCount() == 4
    assert model.rowCount() == 3
    assert model.headerData(0, Qt.Orientation.Horizontal) == "Nombre"
    assert model.headerData(2, Qt.Orientation.Horizontal) == "Artista"
    assert model.headerData(3, Qt.Orientation.Horizontal) == "★"
    # La vista usa el proxy (orden + filtro), no el modelo directamente.
    assert songs.view.model() is songs.proxy


def test_songs_table_fits_columns_and_keeps_star_fixed(
    qapp: QApplication, songs: SongsTable
) -> None:
    view = songs.view
    header = view.horizontalHeader()
    songs.show()
    qapp.processEvents()

    # Ventana ancha: las columnas se reparten el ancho disponible.
    songs.resize(900, 300)
    qapp.processEvents()
    view._fit_columns()  # noqa: SLF001 - tests
    assert header.sectionResizeMode(COLUMN_FAVORITE) == QHeaderView.ResizeMode.Fixed
    assert view.columnWidth(COLUMN_FAVORITE) == FAVORITE_WIDTH
    assert view.columnWidth(COLUMN_DURATION) == DURATION_WIDTH
    assert view.columnWidth(COLUMN_NAME) >= MIN_NAME_WIDTH
    assert view.columnWidth(COLUMN_ARTIST) >= MIN_ARTIST_WIDTH
    assert sum(view.columnWidth(column) for column in range(4)) == view.viewport().width()

    # Ventana estrecha: se respetan los mínimos y aparece scroll horizontal.
    songs.resize(300, 300)
    qapp.processEvents()
    view._fit_columns()  # noqa: SLF001 - tests
    assert view.columnWidth(COLUMN_NAME) == MIN_NAME_WIDTH
    assert view.columnWidth(COLUMN_ARTIST) == MIN_ARTIST_WIDTH
    assert view.columnWidth(COLUMN_FAVORITE) == FAVORITE_WIDTH
    assert sum(view.columnWidth(column) for column in range(4)) > view.viewport().width()
    songs.close()


def test_songs_table_sorts_duration_by_milliseconds(songs: SongsTable) -> None:
    songs.view.sortByColumn(COLUMN_DURATION, Qt.SortOrder.DescendingOrder)

    # Orden real: 2:00 > 1:30 > «—» (0) — no orden lexicográfico.
    titles = [track.title for track in songs.visible_tracks()]
    assert titles[:2] == ["Dos", "Uno"]
    assert titles[2] == "Suelta"


def test_songs_table_filter_narrows_rows(songs: SongsTable) -> None:
    songs.search("Dos")
    assert songs.proxy.rowCount() == 1
    assert [track.title for track in songs.visible_tracks()] == ["Dos"]

    songs.search("")
    assert songs.proxy.rowCount() == 3


def test_songs_activation_emits_track_with_visible_context(songs: SongsTable) -> None:
    received: list[tuple[Track, list[Track]]] = []
    songs.track_activated.connect(lambda t, c: received.append((t, c)))

    songs.view.activated.emit(songs.proxy.index(0, COLUMN_NAME))

    assert len(received) == 1
    track, context = received[0]
    assert isinstance(track, Track)
    assert context == songs.visible_tracks()
    assert track in context


def test_songs_star_column_emits_favorite_toggled(songs: SongsTable) -> None:
    received: list[Track] = []
    songs.favorite_toggled.connect(received.append)

    songs.view.activated.emit(songs.proxy.index(0, COLUMN_FAVORITE))
    assert len(received) == 1

    # Activar otra columna NO emite el alternado de favorito.
    songs.view.activated.emit(songs.proxy.index(0, COLUMN_NAME))
    assert len(received) == 1


# ---------------------------------------------------- diálogo Ajustes
def test_settings_dialog_reads_settings_and_emits_apply(qapp: QApplication) -> None:
    settings = get_settings()
    original_enabled = settings.notifications_enabled
    dialog = SettingsDialog(
        settings,
        notifier_backend="test-backend",
        version="0.1.0",
        library_stats={"tracks": 3, "artists": 1, "albums": 1},
    )

    assert dialog._check_enabled.isChecked() == original_enabled  # noqa: SLF001 - tests

    applied: list[bool] = []
    tested: list[int] = []
    dialog.apply_settings.connect(applied.append)
    dialog.test_notification.connect(lambda: tested.append(1))

    dialog._button_test.click()  # noqa: SLF001 - tests
    assert tested == [1]

    dialog._check_enabled.setChecked(not original_enabled)  # noqa: SLF001 - tests
    dialog._on_accepted()  # noqa: SLF001 - tests

    assert applied == [not original_enabled]
    # El diálogo NO persiste por sí mismo: eso lo hace la ventana.
    assert settings.notifications_enabled == original_enabled


# ------------------------------------------- atajos personalizables (ajustes)
def test_settings_shortcuts_roundtrip_isolated(tmp_path: Path) -> None:
    settings = Settings(tmp_path / "PyAmp-test.conf")

    assert settings.shortcuts == {}  # sin personalización: vacío

    settings.shortcuts = {"next": "Ctrl+9", "play_pause": "F5"}
    assert settings.shortcuts == {"next": "Ctrl+9", "play_pause": "F5"}

    settings.shortcuts = {}
    assert settings.shortcuts == {}


def test_settings_shortcuts_ignores_corrupt_json(tmp_path: Path) -> None:
    settings = Settings(tmp_path / "PyAmp-test.conf")
    settings.set_value("shortcuts/custom", "{no es json")

    assert settings.shortcuts == {}


def test_settings_media_shortcuts_roundtrip_isolated(tmp_path: Path) -> None:
    settings = Settings(tmp_path / "PyAmp-test.conf")

    assert settings.media_shortcuts == {}

    settings.media_shortcuts = {"media_play": "Ctrl+Alt+P", "media_next": "Ctrl+Alt+N"}
    assert settings.media_shortcuts == {
        "media_play": "Ctrl+Alt+P",
        "media_next": "Ctrl+Alt+N",
    }

    settings.media_shortcuts = {}
    assert settings.media_shortcuts == {}


def test_settings_media_shortcuts_ignores_corrupt_json(tmp_path: Path) -> None:
    settings = Settings(tmp_path / "PyAmp-test.conf")
    settings.set_value("shortcuts/media", "{no es json")

    assert settings.media_shortcuts == {}


def test_settings_audio_device_roundtrip(tmp_path: Path) -> None:
    settings = Settings(tmp_path / "PyAmp-test.conf")

    assert settings.audio_device == ""
    settings.audio_device = "bluez_output.AC_12_34"
    assert settings.audio_device == "bluez_output.AC_12_34"
    settings.audio_device = "  "
    assert settings.audio_device == ""


def test_settings_dialog_shortcut_edits_match_catalog(qapp: QApplication, tmp_path: Path) -> None:
    dialog = SettingsDialog(
        Settings(tmp_path / "PyAmp-test.conf"),
        notifier_backend="test-backend",
        version="0.1.0",
    )

    assert set(dialog._shortcut_edits) == set(SHORTCUT_DEFAULTS)  # noqa: SLF001 - tests
    edit = dialog._shortcut_edits["next"]  # noqa: SLF001 - tests
    assert edit.keySequence().toString() == SHORTCUT_DEFAULTS["next"]


def test_settings_dialog_collects_only_custom_shortcuts(qapp: QApplication, tmp_path: Path) -> None:
    dialog = SettingsDialog(
        Settings(tmp_path / "PyAmp-test.conf"),
        notifier_backend="test-backend",
        version="0.1.0",
    )

    collected: list[dict[str, str]] = []
    dialog.apply_shortcuts.connect(lambda mapping: collected.append(dict(mapping)))

    dialog._shortcut_edits["next"].setKeySequence(QKeySequence("Ctrl+9"))  # noqa: SLF001 - tests
    dialog._on_accepted()  # noqa: SLF001 - tests

    assert collected == [{"next": "Ctrl+9"}]


def test_settings_dialog_media_edits_match_catalog(qapp: QApplication, tmp_path: Path) -> None:
    dialog = SettingsDialog(
        Settings(tmp_path / "PyAmp-test.conf"),
        notifier_backend="test-backend",
        version="0.1.0",
    )

    assert set(dialog._media_shortcut_edits) == set(MEDIA_SHORTCUT_DEFAULTS)  # noqa: SLF001
    edit = dialog._media_shortcut_edits["media_next"]  # noqa: SLF001 - tests
    assert edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText) == (
        MEDIA_SHORTCUT_DEFAULTS["media_next"]
    )


def test_settings_dialog_collects_only_custom_media_shortcuts(
    qapp: QApplication, tmp_path: Path
) -> None:
    dialog = SettingsDialog(
        Settings(tmp_path / "PyAmp-test.conf"),
        notifier_backend="test-backend",
        version="0.1.0",
    )

    collected: list[dict[str, str]] = []
    dialog.apply_media_shortcuts.connect(lambda mapping: collected.append(dict(mapping)))

    dialog._media_shortcut_edits["media_next"].setKeySequence(  # noqa: SLF001 - tests
        QKeySequence("Ctrl+Alt+N")
    )
    dialog._on_accepted()  # noqa: SLF001 - tests

    assert collected == [{"media_next": "Ctrl+Alt+N"}]


def test_settings_dialog_can_disable_a_media_shortcut(qapp: QApplication, tmp_path: Path) -> None:
    dialog = SettingsDialog(
        Settings(tmp_path / "PyAmp-test.conf"),
        notifier_backend="test-backend",
        version="0.1.0",
    )

    collected: list[dict[str, str]] = []
    dialog.apply_media_shortcuts.connect(lambda mapping: collected.append(dict(mapping)))

    dialog._media_shortcut_edits["media_next"].clear()  # noqa: SLF001 - tests
    dialog._on_accepted()  # noqa: SLF001 - tests

    assert collected == [{"media_next": ""}]


# ------------------------------------------------ espectrograma
def test_spectrum_widget_paints_and_computes_levels(qapp: QApplication) -> None:
    widget = SpectrumWidget()
    widget.resize(320, 56)

    assert widget.available is None  # aún no se probó la captura

    # Pintar sin señal ni reproducción no debe fallar (grab fuerza paintEvent).
    pixmap = widget.grab()
    assert not pixmap.isNull()

    # FFT de un chunk sintético → BAR_COUNT niveles normalizados 0..1.
    chunk = np.full(CHUNK_FRAMES, 0.2, dtype=np.float32)
    levels = widget._compute(chunk)  # noqa: SLF001 - tests
    assert levels is not None
    assert levels.shape == (BAR_COUNT,)
    assert float(levels.min()) >= 0.0
    assert float(levels.max()) <= 1.0


def test_spectrum_widget_start_stop_and_shutdown_are_safe(qapp: QApplication) -> None:
    widget = SpectrumWidget()
    widget.set_playing(True)
    assert widget.available is None  # aún no llegaron muestras del backend
    widget.push_samples(np.full(CHUNK_FRAMES, 0.1, dtype=np.float32))
    assert widget.available is True
    widget.set_playing(False)

    widget.shutdown()
    widget.shutdown()  # idempotente (closeEvent puede repetirse en tests)


def test_spectrum_widget_is_compact_and_blue_bars(qapp: QApplication) -> None:
    widget = SpectrumWidget()
    assert BAR_COUNT == 11
    assert widget.minimumHeight() == 64
    assert widget.width() == 120  # ancho fijo (no colapsa en filas horizontales)


def test_spectrum_widget_supports_one_or_two_zones(qapp: QApplication) -> None:
    widget = SpectrumWidget()
    assert widget.zones == 2
    widget.set_zones(1)
    assert widget.zones == 1
    assert not widget.grab().isNull()
    widget.set_zones(2)
    assert widget.zones == 2
    assert not widget.grab().isNull()


# ------------------------------------------------------------- letras
def test_parse_lrc_extracts_and_sorts_entries() -> None:
    text = "\n".join(
        [
            "[ti:Canción]",
            "[ar:Artista]",
            "[00:12.50]Segunda línea",
            "[00:01]Primera línea",
            "[00:01.5]Otra marca de la misma línea",
            "Sin marca de tiempo",
        ]
    )

    entries = parse_lrc(text)

    assert entries == [
        (1000, "Primera línea"),
        (1500, "Otra marca de la misma línea"),
        (12500, "Segunda línea"),
    ]


def test_find_lrc_path_prefers_sidecar(tmp_path: Path) -> None:
    audio = tmp_path / "tema-sidecar-test.mp3"
    audio.write_bytes(b"")
    assert find_lrc_path(str(audio)) is None

    sidecar = tmp_path / "tema-sidecar-test.lrc"
    sidecar.write_text("[00:01]Hola", encoding="utf-8")
    assert find_lrc_path(str(audio)) == sidecar


def test_lyrics_window_shows_lrc_and_syncs(qapp: QApplication, tmp_path: Path) -> None:
    audio = tmp_path / "tema-sync-test.mp3"
    audio.write_bytes(b"")
    (tmp_path / "tema-sync-test.lrc").write_text(
        "[00:00]Intro\n[00:10]Estrofa\n[01:00]Final\n", encoding="utf-8"
    )
    window = LyricsWindow()

    window.show_track(Track(path=str(audio), title="Tema"))

    assert window.entries == [(0, "Intro"), (10000, "Estrofa"), (60000, "Final")]
    assert window.active_row == -1

    window.sync_position(500)
    assert window.active_row == 0
    window.sync_position(12000)
    assert window.active_row == 1
    window.sync_position(90000)  # tras el final → última línea
    assert window.active_row == 2
    window.sync_position(12000)  # retroceso (seek atrás) también sigue
    assert window.active_row == 1

    window.reset()
    assert window.entries == []


def test_lyrics_window_without_lrc_is_harmless(qapp: QApplication, tmp_path: Path) -> None:
    audio = tmp_path / "tema-sinletra-test.mp3"
    audio.write_bytes(b"")
    window = LyricsWindow()

    window.show_track(Track(path=str(audio), title="Sin letra"))

    assert window.entries == []
    assert window.showing_placeholder  # «Letra no disponible :(» centrado
    assert window.search_offered  # botón para buscarla en internet
    window.sync_position(1000)  # sin entradas: no-op sin crash
    assert window.active_row == -1
    window.show_track(None)  # sin pista
    assert window.entries == []
    assert window.showing_placeholder
    assert not window.search_offered


def test_lyrics_window_search_button_emits_request(qapp: QApplication, tmp_path: Path) -> None:
    audio = tmp_path / "tema-boton-letra-test.mp3"
    audio.write_bytes(b"")
    window = LyricsWindow()
    window.show_track(Track(path=str(audio), title="Sin letra"))

    received: list[bool] = []
    window.search_requested.connect(lambda: received.append(True))
    window._search_button.click()  # noqa: SLF001 - tests

    assert received == [True]


def test_lyrics_window_manual_search_appears_only_when_automatic_fails(
    qapp: QApplication, tmp_path: Path
) -> None:
    audio = tmp_path / "tema-manual-test.mp3"
    audio.write_bytes(b"")
    window = LyricsWindow()
    window.show_track(Track(path=str(audio), title="Sin letra", artist="Artista"))

    assert window.search_offered
    assert not window.manual_search_offered

    window.set_manual_search_available(True)
    assert window.manual_search_offered

    window.set_searching(True)
    assert not window._manual_button.isEnabled()  # noqa: SLF001 - tests
    window.set_searching(False)
    assert window._manual_button.isEnabled()  # noqa: SLF001 - tests

    window.show_track(None)
    assert not window.manual_search_offered


def test_lyrics_window_offers_search_for_empty_lrc(qapp: QApplication, tmp_path: Path) -> None:
    audio = tmp_path / "tema-letra-vacia-test.mp3"
    audio.write_bytes(b"")
    (tmp_path / "tema-letra-vacia-test.lrc").write_text("  \n", encoding="utf-8")
    window = LyricsWindow()

    window.show_track(Track(path=str(audio), title="Letra vacía"))

    assert window.entries == []
    assert window.showing_placeholder
    assert window.search_offered


def test_lyrics_window_candidate_picker_preview_select_and_cancel(
    qapp: QApplication, tmp_path: Path
) -> None:
    audio = tmp_path / "tema-opciones-test.mp3"
    audio.write_bytes(b"")
    window = LyricsWindow()
    window.show_track(Track(path=str(audio), title="Tema", artist="Artista"))
    options = [
        OnlineLyrics("Tema", "Artista", 200.0, "[00:01]Primera", ""),
        OnlineLyrics("Tema", "Artista", 201.0, "[00:01]Segunda", ""),
        OnlineLyrics("Tema", "Otro", 202.0, "[00:01]Tercera", ""),
    ]
    window.show_candidates(options)

    assert window._options.count() == 3  # noqa: SLF001 - tests
    assert not window._candidate_footer.isHidden()  # noqa: SLF001 - tests
    assert not window._options.isHidden()  # noqa: SLF001 - tests
    assert window.entries == [(1000, "Primera")]

    chosen: list[OnlineLyrics] = []
    window.candidate_chosen.connect(chosen.append)
    window._options.setCurrentRow(1)  # noqa: SLF001 - tests
    assert window.entries == [(1000, "Segunda")]
    window._button_select.click()  # noqa: SLF001 - tests
    assert chosen == [options[1]]

    window._button_cancel.click()  # noqa: SLF001 - tests
    assert window._options.isHidden()  # noqa: SLF001 - tests
    assert window._candidate_footer.isHidden()  # noqa: SLF001 - tests
    assert window.showing_placeholder


def test_lyrics_window_scrolls_synced_lyrics_to_start(qapp: QApplication, tmp_path: Path) -> None:
    audio = tmp_path / "tema-scroll-test.mp3"
    audio.write_bytes(b"")
    (tmp_path / "tema-scroll-test.lrc").write_text(
        "\n".join(f"[00:{index:02d}]Linea {index}" for index in range(60)),
        encoding="utf-8",
    )
    window = LyricsWindow()
    window.show()
    window.show_track(Track(path=str(audio), title="Tema"))
    qapp.processEvents()

    assert window._list.count() == 60  # noqa: SLF001 - tests
    assert window._list.verticalScrollBar().value() == 0  # noqa: SLF001 - tests
    window.close()


def test_lyrics_window_hides_placeholder_when_lrc_exists(
    qapp: QApplication, tmp_path: Path
) -> None:
    audio = tmp_path / "tema-conletra-test.mp3"
    audio.write_bytes(b"")
    (tmp_path / "tema-conletra-test.lrc").write_text("[00:05]Hola\n", encoding="utf-8")
    window = LyricsWindow()

    window.show_track(Track(path=str(audio), title="Con letra"))

    assert window.entries == [(5000, "Hola")]
    assert not window.showing_placeholder  # hay letra: la lista se ve, sin aviso
    assert not window.search_offered


# ------------------------------------------------------- temas (0.1.6)
def test_themes_load_four_including_current(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.themes import DEFAULT_THEME_ID, get_theme, load_themes
    from app.themes import manager as theme_manager

    # Aislar los temas del usuario real: el test solo cuenta los incluidos.
    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)

    themes = load_themes()
    assert len(themes) == 4
    assert DEFAULT_THEME_ID in themes

    current = get_theme(DEFAULT_THEME_ID)
    assert current.native  # el look histórico = estilo del sistema
    assert current.qss == ""

    system = get_theme("sistema")
    assert system.native
    assert system.qss == ""

    for theme_id in ("verde-terminal", "arena-clara"):
        theme = get_theme(theme_id)
        assert not theme.native
        assert "QMainWindow" in theme.qss
        assert theme.spectrum_hue >= 0


def test_get_theme_unknown_id_falls_back_to_default() -> None:
    from app.themes import DEFAULT_THEME_ID, get_theme

    assert get_theme("no-existe").id == DEFAULT_THEME_ID


def test_tabs_stylesheet_uses_theme_colors() -> None:
    from app.themes import DEFAULT_THEME_ID, get_theme, tabs_stylesheet

    theme = get_theme(DEFAULT_THEME_ID)
    qss = tabs_stylesheet(theme)

    assert "QTabWidget::pane" in qss
    assert "QTabBar::tab" in qss
    assert "QMenuBar::item" in qss
    assert "QHeaderView::section" in qss
    assert theme.color("surface_alt") in qss
    assert theme.color("window_text") in qss


def test_history_tabs_apply_theme_stylesheet(qapp: QApplication) -> None:
    from app.themes import DEFAULT_THEME_ID, get_theme
    from app.ui.history_window import HistoryWindow

    theme = get_theme(DEFAULT_THEME_ID)
    window = HistoryWindow([], theme=theme)

    assert "QTabBar::tab" in window._tabs.styleSheet()  # noqa: SLF001 - tests
    assert theme.color("surface_alt") in window._tabs.styleSheet()  # noqa: SLF001 - tests


# ------------------------------------------- diálogo Ajustes en pestañas
def test_settings_dialog_has_tabs_and_appearance(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QTabWidget

    from app.themes import manager as theme_manager

    # Sin temas de usuario: la combo = 3 temas incluidos + «Crear tema nuevo…».
    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)

    dialog = SettingsDialog(
        get_settings(),
        notifier_backend="test-backend",
        version="0.1.8",
    )
    tabs = dialog.findChild(QTabWidget)
    assert tabs is not None
    labels = [tabs.tabText(i) for i in range(tabs.count())]
    assert labels == ["General", "Apariencia", "Atajos", "Avanzado"]
    # Notificaciones e Información viven dentro de la pestaña General.
    from PySide6.QtWidgets import QGroupBox

    general = tabs.widget(0)
    groups = {box.title() for box in general.findChildren(QGroupBox)}
    assert {"Idioma", "Notificaciones", "Información"} <= groups
    # La combo de temas enumera los 4 temas + «Crear tema nuevo…».
    from app.ui.settings_dialog import CREATE_THEME_SENTINEL

    assert dialog._combo_theme.count() == 5  # noqa: SLF001 - tests
    assert (
        dialog._combo_theme.itemData(dialog._combo_theme.count() - 1)  # noqa: SLF001 - tests
        == CREATE_THEME_SENTINEL
    )
    assert dialog._create_group.isVisible() is False  # noqa: SLF001 - tests


def test_settings_advanced_tab_tiene_restaurar_fabrica(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QLabel, QPushButton, QTabWidget

    from app.themes import manager as theme_manager

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)

    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")
    tabs = dialog.findChild(QTabWidget)
    assert tabs is not None
    advanced = tabs.widget(tabs.count() - 1)
    texts = [label.text() for label in advanced.findChildren(QLabel)]
    assert any("Borra la biblioteca de canciones" in text for text in texts)
    buttons = [button.text() for button in advanced.findChildren(QPushButton)]
    assert "Restaurar valores de fábrica" in buttons


def test_settings_theme_selector_and_name_share_row(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.themes import manager as theme_manager

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")

    assert dialog._combo_theme.parent() is dialog._edit_current_name.parent()  # noqa: SLF001


def test_settings_info_shows_author_os_and_install(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QLabel

    from app.themes import manager as theme_manager

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")

    texts = [label.text() for label in dialog.findChildren(QLabel)]
    assert "Danix13-glich" in texts
    assert any("(" in text and ")" in text for text in texts)  # sistema
    assert dialog._button_install.text() == "Instalar"  # noqa: SLF001
    assert not hasattr(dialog, "_install_progress")  # la barra vive en su ventana


def test_settings_oculta_instalar_si_ya_esta_instalada(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.themes import manager as theme_manager
    from app.ui import settings_dialog as settings_dialog_module

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    monkeypatch.setattr(settings_dialog_module, "is_installed_application", lambda: True)

    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")

    assert dialog._button_install.isHidden()  # noqa: SLF001 - tests
    assert not dialog._uninstall_box.isHidden()  # noqa: SLF001 - tests
    assert not dialog._button_uninstall.isHidden()  # noqa: SLF001 - tests


def test_settings_oculta_desinstalar_si_no_esta_instalada(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.themes import manager as theme_manager
    from app.ui import settings_dialog as settings_dialog_module

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    monkeypatch.setattr(settings_dialog_module, "is_installed_application", lambda: False)

    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")

    assert dialog._uninstall_box.isHidden()  # noqa: SLF001 - tests
    assert dialog._button_uninstall.isHidden()  # noqa: SLF001 - tests


def test_settings_oculta_instalar_al_completar(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.themes import manager as theme_manager
    from app.ui import settings_dialog as settings_dialog_module
    from app.utils.installer import InstallResult

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    monkeypatch.setattr(settings_dialog_module, "is_installed_application", lambda: False)

    class FakeInstallDialog:
        def __init__(self, parent: object) -> None:
            self.error = ""
            self.install_result = InstallResult(ok=True, message="ok")

        def start(self) -> None:
            pass

        def exec(self) -> int:
            return 0

    monkeypatch.setattr(settings_dialog_module, "InstallDialog", FakeInstallDialog)
    monkeypatch.setattr(settings_dialog_module.QMessageBox, "information", lambda *args: None)

    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")
    dialog._on_install()  # noqa: SLF001 - tests

    assert dialog._button_install.isHidden()  # noqa: SLF001 - tests
    assert dialog._install_box.isHidden()  # noqa: SLF001 - tests
    assert not dialog._uninstall_box.isHidden()  # noqa: SLF001 - tests
    assert not dialog._button_uninstall.isHidden()  # noqa: SLF001 - tests


def test_settings_boton_desinstalar_emite_senal_tras_confirmar(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from app.themes import manager as theme_manager
    from app.ui import settings_dialog as settings_dialog_module

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    monkeypatch.setattr(settings_dialog_module, "is_installed_application", lambda: True)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: QMessageBox.StandardButton.Yes)

    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")
    received: list[bool] = []
    dialog.uninstall_requested.connect(lambda: received.append(True))

    dialog._on_uninstall()  # noqa: SLF001 - tests

    assert received == [True]


def test_settings_boton_desinstalar_no_hace_nada_si_cancela(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from app.themes import manager as theme_manager
    from app.ui import settings_dialog as settings_dialog_module

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    monkeypatch.setattr(settings_dialog_module, "is_installed_application", lambda: True)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: QMessageBox.StandardButton.No)

    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")
    received: list[bool] = []
    dialog.uninstall_requested.connect(lambda: received.append(True))

    dialog._on_uninstall()  # noqa: SLF001 - tests

    assert received == []


def test_settings_restaurar_fabrica_emite_sin_borrar_por_si_solo(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from app.core.settings import Settings
    from app.themes import manager as theme_manager

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: QMessageBox.StandardButton.Yes)

    settings = Settings(tmp_path / "reset.conf")
    settings.volume = 55
    settings.last_playback = {"path": "/tmp/x.mp3", "position_ms": 1000}
    dialog = SettingsDialog(settings, notifier_backend="test", version="0.2.1")
    received: list[bool] = []
    dialog.factory_reset.connect(lambda: received.append(True))

    dialog._on_factory_reset()  # noqa: SLF001 - tests

    assert received == [True]
    # La ventana principal es quien borra biblioteca, temas y ajustes.
    assert settings.volume == 55
    assert settings.last_playback is not None


def test_installer_source_mode_creates_desktop_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import platform

    if platform.system() != "Linux":
        pytest.skip("la instalación desde código solo se prueba en Linux")

    from app.utils import installer

    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "app"
    (root / "assets").mkdir(parents=True)
    (root / "main.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(installer, "source_root", lambda: root)

    result = installer.install_application()

    assert result.ok is True
    assert installer.is_installed_application() is True
    desktop = tmp_path / ".local" / "share" / "applications" / "pyamp.desktop"
    assert desktop.is_file()
    content = desktop.read_text(encoding="utf-8")
    assert "Exec=" in content and "main.py" in content
    assert "Icon=" in content


def test_remove_installer_deletes_file(tmp_path: Path) -> None:
    from app.utils.installer import remove_installer

    target = tmp_path / "pyamp_0.2.1.AppImage"
    target.write_text("binario", encoding="utf-8")

    assert remove_installer(str(target)) is True
    assert target.exists() is False
    assert remove_installer(str(target)) is False


def test_settings_theme_rename_only_for_custom(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.themes import DEFAULT_THEME_ID, create_custom_theme, get_theme
    from app.themes import manager as theme_manager

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    theme = create_custom_theme("#101010", "#eeeeee", "#ff8800", name="Atardecer")

    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")

    default_index = dialog._combo_theme.findData(DEFAULT_THEME_ID)  # noqa: SLF001
    dialog._combo_theme.setCurrentIndex(default_index)  # noqa: SLF001
    assert dialog._edit_current_name.isEnabled() is False  # noqa: SLF001
    assert dialog._btn_delete_theme.isEnabled() is False  # noqa: SLF001

    custom_index = dialog._combo_theme.findData(theme.id)  # noqa: SLF001
    dialog._combo_theme.setCurrentIndex(custom_index)  # noqa: SLF001
    assert dialog._edit_current_name.isEnabled() is True  # noqa: SLF001
    assert dialog._btn_delete_theme.isEnabled() is True  # noqa: SLF001
    assert dialog._edit_current_name.text() == "Atardecer"  # noqa: SLF001

    dialog._edit_current_name.setText("Noche")  # noqa: SLF001
    dialog._on_accepted()  # noqa: SLF001
    assert get_theme(theme.id).name == "Noche"


def test_settings_delete_removes_custom_theme(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from app.themes import create_custom_theme, is_custom_theme
    from app.themes import manager as theme_manager

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    theme = create_custom_theme("#101010", "#eeeeee", "#ff8800", name="Temporal")

    dialog = SettingsDialog(get_settings(), notifier_backend="test", version="0.2.1")
    dialog._combo_theme.setCurrentIndex(  # noqa: SLF001
        dialog._combo_theme.findData(theme.id)  # noqa: SLF001
    )
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
    )

    dialog._on_delete_theme()  # noqa: SLF001

    assert is_custom_theme(theme.id) is False
    assert dialog._combo_theme.findData(theme.id) == -1  # noqa: SLF001
    assert dialog._btn_delete_theme.isEnabled() is False  # noqa: SLF001


def test_delete_all_custom_themes_borra_solo_los_del_usuario(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.themes import create_custom_theme, delete_all_custom_themes, is_custom_theme
    from app.themes import manager as theme_manager

    monkeypatch.setattr(theme_manager, "USER_THEMES_DIR", tmp_path / "themes")
    monkeypatch.setattr(theme_manager, "_cache", None)
    first = create_custom_theme("#101010", "#eeeeee", "#ff8800", name="Uno")
    second = create_custom_theme("#202020", "#dddddd", "#00aa88", name="Dos")

    removed = delete_all_custom_themes()

    assert removed == 2
    assert is_custom_theme(first.id) is False
    assert is_custom_theme(second.id) is False
    assert list((tmp_path / "themes").glob("*.json")) == []


def test_settings_dialog_emits_appearance(qapp: QApplication) -> None:
    dialog = SettingsDialog(
        get_settings(),
        notifier_backend="test-backend",
        version="0.1.6",
    )
    received: list[tuple[str, bool, bool, int]] = []
    dialog.apply_appearance.connect(lambda t, s, c, z: received.append((t, s, c, z)))

    dialog._combo_theme.setCurrentIndex(1)  # noqa: SLF001 - tests
    dialog._check_spectrum.setChecked(False)  # noqa: SLF001 - tests
    dialog._combo_spectrum_zones.setCurrentIndex(  # noqa: SLF001 - tests
        dialog._combo_spectrum_zones.findData(1)  # noqa: SLF001 - tests
    )
    dialog._on_accepted()  # noqa: SLF001 - tests

    assert len(received) == 1
    theme_id, spectrum, _cover, zones = received[0]
    assert theme_id == dialog._combo_theme.currentData()  # noqa: SLF001 - tests
    assert spectrum is False
    assert zones == 1


# ------------------------------------------- vista Favoritos (Ctrl+3)
def test_songs_table_favorites_only_mode(songs: SongsTable, db: LibraryDatabase) -> None:
    assert songs.favorites_only is False
    db.toggle_favorite(str(Path(db.path).parent / "dos.wav"))

    songs.set_favorites_only(True)

    assert songs.favorites_only is True
    titles = [track.title for track in songs.visible_tracks()]
    assert titles == ["Dos"]


def test_songs_table_refresh_requested_signal(songs: SongsTable) -> None:
    received: list[int] = []
    songs.refresh_requested.connect(lambda: received.append(1))

    songs._button_refresh.click()  # noqa: SLF001 - tests

    assert received == [1]


def test_settings_library_folders_roundtrip(tmp_path: Path) -> None:
    settings = Settings(tmp_path / "PyAmp-test.conf")

    assert settings.library_folders == []
    settings.library_folders = ["/música/a", "/música/a", " /música/b ", ""]
    assert settings.library_folders == ["/música/a", "/música/b"]
    settings.library_folders = []
    assert settings.library_folders == []


# ------------------------------------------------ letras: salto y editor
def test_lyrics_window_seek_requested_on_double_click(qapp: QApplication, tmp_path: Path) -> None:
    audio = tmp_path / "tema-seekclick-test.mp3"
    audio.write_bytes(b"")
    (tmp_path / "tema-seekclick-test.lrc").write_text(
        "[00:00]Intro\n[00:10]Estrofa\n", encoding="utf-8"
    )
    window = LyricsWindow()
    window.show_track(Track(path=str(audio), title="Tema"))

    received: list[int] = []
    window.seek_requested.connect(received.append)

    window._list.itemActivated.emit(window._list.item(1))  # noqa: SLF001 - tests
    assert received == [10000]

    window._list.itemActivated.emit(window._list.item(0))  # noqa: SLF001 - tests
    assert received == [10000, 0]


def test_lyrics_editor_saves_new_file_with_song_name(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.ui.lyrics_editor as editor_module

    # LYRICS_DIR es una constante de módulo: se inyecta una carpeta temporal
    # (aislado; nunca la biblioteca real de letras del usuario).
    lyrics_dir = tmp_path / "lyrics"
    monkeypatch.setattr(editor_module, "LYRICS_DIR", lyrics_dir)

    audio = tmp_path / "cancion-nueva-test.mp3"
    audio.write_bytes(b"")
    dialog = editor_module.LyricsEditorDialog(Track(path=str(audio), title="Canción nueva"))
    assert dialog.target_path == lyrics_dir / "cancion-nueva-test.lrc"
    assert not dialog.target_path.is_file()  # aún no guardada

    dialog._editor.setPlainText("[00:01]Hola\n[00:05]Adiós")  # noqa: SLF001 - tests
    dialog._on_save()  # noqa: SLF001 - tests

    assert dialog.target_path.is_file()
    text = dialog.target_path.read_text(encoding="utf-8")
    assert "[00:01]Hola" in text and "[00:05]Adiós" in text


def test_lyrics_editor_edits_existing_sidecar(qapp: QApplication, tmp_path: Path) -> None:
    from app.ui.lyrics_editor import LyricsEditorDialog

    audio = tmp_path / "tema-editar-test.mp3"
    audio.write_bytes(b"")
    sidecar = tmp_path / "tema-editar-test.lrc"
    sidecar.write_text("[00:03]Original", encoding="utf-8")

    dialog = LyricsEditorDialog(Track(path=str(audio), title="Tema"))

    assert dialog.target_path == sidecar
    assert "[00:03]Original" in dialog._editor.toPlainText()  # noqa: SLF001 - tests


def test_lyrics_editor_lines_are_buttons_and_close_applies_temp(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QPushButton

    import app.ui.lyrics_editor as editor_module

    assert editor_module.stamp_line("Hola", 65_000) == "[01:05]Hola"
    assert editor_module.stamp_line("[00:10] Hola", 65_000) == "[01:05]Hola"
    assert editor_module.format_clock(65_000) == "01:05"

    lyrics_dir = tmp_path / "letras"
    monkeypatch.setattr(editor_module, "LYRICS_DIR", lyrics_dir)
    audio = tmp_path / "tema-sincro.mp3"
    audio.write_bytes(b"")

    dialog = editor_module.LyricsEditorDialog(Track(path=str(audio), title="Tema"))
    dialog._editor.setPlainText(
        "Primera línea\nSegunda línea\n\nTercera línea"
    )  # noqa: SLF001 - tests
    dialog._refresh_lines()  # noqa: SLF001 - tests

    labels = [button.text() for button in dialog.findChildren(QPushButton)]
    assert "Primera línea" in labels
    assert "Segunda línea" in labels
    assert "Tercera línea" in labels
    # Sin reproductor no se puede reproducir desde el editor.
    play = next(
        button for button in dialog.findChildren(QPushButton) if button.text().startswith("▶")
    )
    assert not play.isEnabled()

    # Cerrar la ventana hace que la letra temporal sustituya al original.
    dialog.done(0)
    assert dialog.target_path.is_file()
    assert "Primera línea" in dialog.target_path.read_text(encoding="utf-8")
    assert not dialog.temp_path.exists()


def test_lyrics_editor_rewinds_only_the_same_playing_track(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.ui.lyrics_editor as editor_module
    from app.core.player import STATE_PAUSED, STATE_PLAYING

    class FakePlayer(QObject):
        position_changed = Signal(int)
        playback_state_changed = Signal(str)

        def __init__(self, track: Track, state: str) -> None:
            super().__init__()
            self.current_track = track
            self.state = state
            self.hold_at_end = False
            self.seeks: list[int] = []

        def seek(self, position_ms: int) -> None:
            self.seeks.append(position_ms)

        def position_ms(self) -> int:
            return 0

        def duration_ms(self) -> int:
            return 0

    lyrics_dir = tmp_path / "letras-rewind"
    monkeypatch.setattr(editor_module, "LYRICS_DIR", lyrics_dir)
    audio = tmp_path / "tema-rewind.mp3"
    audio.write_bytes(b"")
    track = Track(path=str(audio), title="Tema")

    playing_same = FakePlayer(track, STATE_PLAYING)
    editor_module.LyricsEditorDialog(track, player=playing_same)  # type: ignore[arg-type]
    assert playing_same.seeks == [0]

    paused_same = FakePlayer(track, STATE_PAUSED)
    editor_module.LyricsEditorDialog(track, player=paused_same)  # type: ignore[arg-type]
    assert paused_same.seeks == []

    other = Track(path=str(tmp_path / "otra.mp3"), title="Otra")
    playing_other = FakePlayer(other, STATE_PLAYING)
    editor_module.LyricsEditorDialog(track, player=playing_other)  # type: ignore[arg-type]
    assert playing_other.seeks == []


def test_lyrics_editor_activates_hold_at_end_with_player(
    qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.ui.lyrics_editor as editor_module
    from app.core.player import Player
    from app.core.settings import Settings

    lyrics_dir = tmp_path / "letras-hold"
    monkeypatch.setattr(editor_module, "LYRICS_DIR", lyrics_dir)
    audio = tmp_path / "tema-hold.mp3"
    audio.write_bytes(b"")

    player = Player(settings=Settings(tmp_path / "hold.conf"))
    try:
        assert player.hold_at_end is False
        dialog = editor_module.LyricsEditorDialog(
            Track(path=str(audio), title="Tema"), player=player
        )
        # Mientras se edita la letra, al terminar la canción no se pasa a la siguiente.
        assert player.hold_at_end is True
        assert dialog._button_play.isEnabled()  # noqa: SLF001 - tests

        dialog.done(0)
        assert player.hold_at_end is False
    finally:
        player.shutdown()


# ------------------------------------------- espectro: captura y privacidad
def test_spectrum_stop_capture_keeps_availability(qapp: QApplication) -> None:
    widget = SpectrumWidget()
    widget.set_playing(True)
    widget.push_samples(np.full(CHUNK_FRAMES, 0.1, dtype=np.float32))
    widget.stop_capture()
    assert widget._pending is None  # noqa: SLF001 - tests
    # Sigue pudiendo reanudarse (set_playing(True) de nuevo).
    widget.set_playing(False)
    widget.set_playing(True)
    assert widget.available is True
    widget.shutdown()


def test_spectrum_set_hue_changes_bar_color(qapp: QApplication) -> None:
    widget = SpectrumWidget()
    assert widget._hue == 210  # noqa: SLF001 - tests (azul por defecto)
    widget.set_hue(140)
    assert widget._hue == 140  # noqa: SLF001 - tests
    widget.set_hue(9999)
    assert widget._hue == 359  # noqa: SLF001 - tests (recortado)


def test_spectrum_set_colors_follow_theme(qapp: QApplication) -> None:
    widget = SpectrumWidget()
    assert widget._bg_color.name() == "#181818"  # noqa: SLF001 - tests
    widget.set_spectrum_colors("#e3d7c3", "#bfae90")
    assert widget._bg_color.name() == "#e3d7c3"  # noqa: SLF001 - tests
    assert widget._line_color.name() == "#bfae90"  # noqa: SLF001 - tests
    widget.set_spectrum_colors("no-es-color", "#000000")  # inválido: se ignora
    assert widget._bg_color.name() == "#e3d7c3"  # noqa: SLF001 - tests


def test_format_album_label_hides_placeholder_year() -> None:
    from app.ui.library_panel import format_album_label

    assert format_album_label("Disco", "0000") == "Disco"
    assert format_album_label("Disco", "0") == "Disco"
    assert format_album_label("Disco", None) == "Disco"
    assert format_album_label("Disco", "2020") == "Disco (2020)"


def test_download_panel_emite_estado_fuera_del_layout(qapp: QApplication) -> None:
    from app.ui.download_panel import DownloadPanel

    panel = DownloadPanel()
    received: list[str] = []
    panel.status_message.connect(received.append)

    panel.set_status("Buscando canciones…")

    assert received == ["Buscando canciones…"]
    assert panel.status_label.isVisible() is False
    assert panel.layout().indexOf(panel.status_label) == -1


def test_download_panel_redondea_la_duracion_total(qapp: QApplication) -> None:
    from app.ui.download_panel import DownloadPanel

    panel = DownloadPanel()
    panel._on_results(  # noqa: SLF001 - tests
        [{"title": "Yo Pa Ti Toa", "artist": "Ana Mena", "duration_ms": 213_821}]
    )

    assert panel._table.item(0, 2).text() == "3:34"  # noqa: SLF001 - tests


def test_placeholder_pixmap_se_cachea_por_tamano(qapp: QApplication) -> None:
    from app.ui.cover_widget import placeholder_pixmap

    assert placeholder_pixmap(48) is placeholder_pixmap(48)
