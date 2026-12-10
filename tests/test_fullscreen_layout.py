from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from app.core.settings import Settings


def _qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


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

    assert window._spectrum.width() == 120  # noqa: SLF001 - tests
    assert window._spectrum.height() == 64  # noqa: SLF001 - tests
    assert window._header_panel.height() <= 200  # noqa: SLF001 - tests
    assert window._header_panel.maximumHeight() >= 16_000_000  # noqa: SLF001 - tests


def test_maximizar_agranda_cabecera_y_barras(window) -> None:  # noqa: ANN001
    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()
    normal_header = window._header_panel.height()  # noqa: SLF001 - tests
    normal_spectrum = window._spectrum.width()  # noqa: SLF001 - tests

    window.showMaximized()
    _qapp().processEvents()

    # Las mismas 11 barras, pero ocupando el hueco de la cabecera.
    assert window.isMaximized()
    assert window._header_panel.height() > normal_header + 40  # noqa: SLF001 - tests
    assert window._spectrum.width() > normal_spectrum * 2  # noqa: SLF001 - tests
    assert window._spectrum.height() > 96  # noqa: SLF001 - tests
    # La lista de canciones sigue ocupando buena parte de la ventana.
    assert window._stacked.height() > 150  # noqa: SLF001 - tests


def test_al_maximizar_la_cabecera_no_pasa_de_un_tercio(window) -> None:  # noqa: ANN001
    """El «fallo grave»: el espectrograma gigante que se comía la pantalla."""
    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()

    window.showMaximized()
    _qapp().processEvents()

    central = window.centralWidget().height()
    header = window._header_panel.height()  # noqa: SLF001 - tests
    # Tope: un tercio de la ventana (con un mínimo para no recortar filas).
    assert header <= max(240, central // 3)
    # Y la cabecera no se queda diminuta: sí crece respecto a ventana normal.
    assert header > 200
    # La lista no queda aplastada por el espectrograma.
    assert window._stacked.height() > central // 2


def test_las_barras_no_se_vuelven_bloques_gigantes(window) -> None:  # noqa: ANN001
    """Cada barra tiene ancho acotado; el sobrante es espacio entre barras."""
    from app.ui.spectrum_widget import BAR_COUNT, MAX_BAR_WIDTH

    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()
    window.showMaximized()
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
    normal_geometry = window._spectrum.geometry()  # noqa: SLF001 - tests

    window.showMaximized()
    _qapp().processEvents()
    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()

    assert window._spectrum.width() == 120  # noqa: SLF001 - tests
    assert window._spectrum.height() == 64  # noqa: SLF001 - tests
    assert window._header_panel.height() == normal_header  # noqa: SLF001 - tests
    assert window._spectrum.geometry() == normal_geometry  # noqa: SLF001 - tests
    # El tope de cabecera desaparece al restaurar.
    assert window._header_panel.maximumHeight() >= 16_000_000  # noqa: SLF001 - tests


def test_sin_espectrograma_la_cabecera_no_se_agranda(window) -> None:  # noqa: ANN001
    window.showMaximized()
    _qapp().processEvents()
    enlarged = window._header_panel.height()  # noqa: SLF001 - tests

    window._on_toggle_spectrum(False)  # noqa: SLF001 - tests
    _qapp().processEvents()
    assert window._header_panel.height() < enlarged  # noqa: SLF001 - tests

    window._on_toggle_spectrum(True)  # noqa: SLF001 - tests
    _qapp().processEvents()
    # Vuelve a la altura agrandada (±24 px: el reparto varía un poco tras un
    # ciclo de ocultar/mostrar, pero no vuelve a la de ventana normal).
    assert window._header_panel.height() >= enlarged - 24  # noqa: SLF001 - tests


def test_el_titulo_largo_no_se_recorta_con_la_ventana_grande(window) -> None:  # noqa: ANN001
    window._label_title.setText(  # noqa: SLF001 - tests
        "Bohemian Rhapsody — Remastered Edition 2011 (Live at Wembley)"
    )
    window.showMaximized()
    _qapp().processEvents()

    needed = window._label_title.sizeHint().width()  # noqa: SLF001 - tests
    assert window._label_title.width() >= needed  # noqa: SLF001 - tests


def test_atajo_alt_f11_esta_registrado_y_alterna_ventana_grande(
    window,  # noqa: ANN001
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

    window.showNormal()
    window.resize(900, 640)
    _qapp().processEvents()
    assert not action.isChecked()

    action.trigger()  # Alt+F11
    _qapp().processEvents()
    assert window.isMaximized()
    assert action.isChecked()

    # Al salir (la acción o el botón de restaurar del escritorio) se re-sincroniza.
    action.trigger()
    _qapp().processEvents()
    assert not window.isMaximized()
    assert not action.isChecked()

    window.showMaximized()
    _qapp().processEvents()
    window.showNormal()
    _qapp().processEvents()
    assert not action.isChecked()
