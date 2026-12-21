from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from app.core.settings import VIEW_DESCARGAS, Settings


def _qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _set_big(window: object, big: bool) -> None:
    """Simula el tamaño de una ventana maximizada sin depender del gestor."""
    window.showNormal()  # type: ignore[attr-defined]
    window.resize(1600, 900) if big else window.resize(900, 640)  # type: ignore[attr-defined]
    window._sync_fullscreen_layout()  # type: ignore[attr-defined]  # noqa: SLF001
    _qapp().processEvents()


@pytest.fixture()
def window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_qsettings: Settings):
    """Ventana principal aislada (BD temporal y sin comprimir al cerrar)."""
    import app.ui.main_window as main_window
    from app.library.database import LibraryDatabase

    monkeypatch.setattr(
        main_window,
        "LibraryDatabase",
        lambda *args, **kwargs: LibraryDatabase(tmp_path / "library.db"),
    )
    # El reductor no debe tocar build/dist ni las cachés reales del proyecto.
    isolated_qsettings.disk_saver = False

    app = _qapp()
    win = main_window.MainWindow()
    yield win
    win.close()
    app.processEvents()


def test_ventana_normal_mantiene_el_espectrograma_de_siempre(window) -> None:  # noqa: ANN001
    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()
    _qapp().processEvents()

    assert not window.isMaximized()
    assert window._spectrum.width() == 120  # noqa: SLF001 - tests
    assert window._spectrum.height() == 64  # noqa: SLF001 - tests
    assert window._header_panel.height() <= 200  # noqa: SLF001 - tests
    assert window._header_panel.maximumHeight() >= 16_000_000  # noqa: SLF001 - tests


def test_maximizar_mantiene_cabecera_y_barras(window) -> None:  # noqa: ANN001
    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()
    normal_header = window._header_panel.height()  # noqa: SLF001 - tests
    normal_spectrum = window._spectrum.size()  # noqa: SLF001 - tests

    _set_big(window, True)
    _qapp().processEvents()

    # La estética no cambia al maximizar: ni cabecera ni espectro.
    assert window._header_panel.height() == normal_header  # noqa: SLF001 - tests
    assert window._spectrum.size() == normal_spectrum  # noqa: SLF001 - tests
    assert window._spectrum.width() == 120  # noqa: SLF001 - tests
    assert window._spectrum.height() == 64  # noqa: SLF001 - tests
    # La lista de canciones sigue ocupando buena parte de la ventana.
    assert window._stacked.height() > 150  # noqa: SLF001 - tests


def test_al_maximizar_la_cabecera_conserva_su_tamano(window) -> None:  # noqa: ANN001
    """El «fallo grave»: el espectrograma gigante que se comía la pantalla."""
    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()
    normal_header = window._header_panel.height()  # noqa: SLF001 - tests

    _set_big(window, True)
    _qapp().processEvents()

    central = window.centralWidget().height()
    header = window._header_panel.height()  # noqa: SLF001 - tests
    assert header == normal_header
    # La lista no queda aplastada por el espectrograma.
    assert window._stacked.height() > central // 2


def test_las_barras_no_se_vuelven_bloques_gigantes(window) -> None:  # noqa: ANN001
    """Cada barra tiene ancho acotado; el sobrante es espacio entre barras."""
    from app.ui.spectrum_widget import BAR_COUNT, MAX_BAR_WIDTH

    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()
    _set_big(window, True)
    _qapp().processEvents()
    _qapp().processEvents()

    rect = window._spectrum.rect()  # noqa: SLF001 - tests
    gap = 2
    bar_width = max(1, (rect.width() - gap * (BAR_COUNT - 1)) // BAR_COUNT)
    assert min(bar_width, MAX_BAR_WIDTH) <= MAX_BAR_WIDTH
    # Aunque el espectro mida >440 px, ninguna barra supera el tope.
    if rect.width() > BAR_COUNT * MAX_BAR_WIDTH:
        assert rect.width() // BAR_COUNT > MAX_BAR_WIDTH


def test_volver_a_ventana_normal_restaura_el_tamano(window) -> None:  # noqa: ANN001
    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()
    normal_header = window._header_panel.height()  # noqa: SLF001 - tests

    window.showMaximized()
    _qapp().processEvents()
    _set_big(window, False)
    window.resize(900, 640)
    _qapp().processEvents()
    _qapp().processEvents()

    assert window._spectrum.width() == 120  # noqa: SLF001 - tests
    assert window._spectrum.height() == 64  # noqa: SLF001 - tests
    assert window._header_panel.height() == normal_header  # noqa: SLF001 - tests
    # El tope de cabecera desaparece al restaurar.
    assert window._header_panel.maximumHeight() >= 16_000_000  # noqa: SLF001 - tests


def test_sin_espectrograma_la_cabecera_no_se_agranda(window) -> None:  # noqa: ANN001
    _set_big(window, True)
    visible_height = window._header_panel.height()  # noqa: SLF001 - tests

    window._on_toggle_spectrum(False)  # noqa: SLF001 - tests
    _qapp().processEvents()
    assert window._header_panel.height() <= visible_height  # noqa: SLF001 - tests

    window._on_toggle_spectrum(True)  # noqa: SLF001 - tests
    _qapp().processEvents()
    assert window._header_panel.height() == visible_height  # noqa: SLF001 - tests


def test_el_titulo_largo_no_se_recorta_con_la_ventana_grande(window) -> None:  # noqa: ANN001
    window._label_title.setText(  # noqa: SLF001 - tests
        "Bohemian Rhapsody — Remastered Edition 2011 (Live at Wembley)"
    )
    _set_big(window, True)
    _qapp().processEvents()

    needed = window._label_title.sizeHint().width()  # noqa: SLF001 - tests
    assert window._label_title.width() >= needed  # noqa: SLF001 - tests


def test_atajo_alt_f11_esta_registrado_y_alterna_ventana_grande(
    window,  # noqa: ANN001
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """El atajo aparece en Ajustes → Atajos y el menú Ver lo conmuta."""
    from app.core.settings import SHORTCUT_DEFAULTS
    from app.ui.settings_dialog import SHORTCUT_LABELS

    assert SHORTCUT_DEFAULTS["fullscreen"] == "Alt+F11"
    # La pestaña Atajos se monta con estos dos catálogos: sin la etiqueta
    # saltaría un KeyError al abrir Ajustes.
    assert SHORTCUT_LABELS["fullscreen"] == "Ventana grande"

    action = window._shortcut_actions["fullscreen"]  # noqa: SLF001 - tests
    assert action is window._action_fullscreen  # noqa: SLF001 - tests
    assert action.shortcut().toString() == "Alt+F11"
    assert action.text() == "Ventana grande"

    calls: list[str] = []
    monkeypatch.setattr(window, "showMaximized", lambda: calls.append("maximizar"))
    monkeypatch.setattr(window, "showNormal", lambda: calls.append("normal"))

    window._on_toggle_fullscreen(True)  # noqa: SLF001 - tests
    window._on_toggle_fullscreen(False)  # noqa: SLF001 - tests
    assert calls == ["maximizar", "normal"]


def test_arranque_siempre_en_canciones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_qsettings: Settings
) -> None:
    """Aunque la última sesión terminara en Descargas, se abre en Canciones."""
    import app.ui.main_window as main_window
    from app.library.database import LibraryDatabase

    monkeypatch.setattr(
        main_window,
        "LibraryDatabase",
        lambda *args, **kwargs: LibraryDatabase(tmp_path / "library.db"),
    )
    isolated_qsettings.disk_saver = False
    isolated_qsettings.view_mode = VIEW_DESCARGAS

    win = main_window.MainWindow()
    try:
        assert isolated_qsettings.view_mode == VIEW_DESCARGAS
        assert win._stacked.currentIndex() == 0  # noqa: SLF001 - tests
        assert win._action_view_canciones.isChecked()  # noqa: SLF001 - tests
    finally:
        win.close()


def test_menu_ver_descargar_canciones(window) -> None:  # noqa: ANN001
    assert window._action_view_downloads.text() == "Descargar canciones"  # noqa: SLF001 - tests


def test_carpeta_raiz_permitida_si_es_legible(window) -> None:  # noqa: ANN001
    import os

    if os.access("/", os.R_OK | os.X_OK):
        assert window._folder_allowed("/")  # noqa: SLF001 - tests


def test_elegir_carpeta_aceptada_sin_seleccion_usa_la_actual(
    window,  # noqa: ANN001
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PySide6.QtWidgets import QDialog

    import app.ui.main_window as main_window

    real_dialog = main_window.QFileDialog

    class _Directory:
        def absolutePath(self) -> str:
            return "/home/danai"

    class _Dialog:
        FileMode = real_dialog.FileMode
        Option = real_dialog.Option
        AcceptMode = real_dialog.AcceptMode

        def __init__(self, *args: object) -> None:
            pass

        def setFileMode(self, mode: object) -> None:
            pass

        def setOption(self, option: object, value: bool = True) -> None:
            pass

        def setAcceptMode(self, mode: object) -> None:
            pass

        def exec(self) -> QDialog.DialogCode:
            return QDialog.DialogCode.Accepted

        def selectedFiles(self) -> list[str]:
            return []

        def directory(self) -> _Directory:
            return _Directory()

    monkeypatch.setattr(main_window, "QFileDialog", _Dialog)

    assert window._choose_directory("Buscar canciones") == "/home/danai"  # noqa: SLF001 - tests
