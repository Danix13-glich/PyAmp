#!/usr/bin/env python3

from __future__ import annotations

import logging
import platform
import sys
from pathlib import Path

# Garantiza que `src/` esté en sys.path aunque se ejecute desde cualquier lugar (imports tipo `from app...`).
_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

# Los certificados TLS se configuran antes de cualquier conexión: dentro del
# AppImage/.exe/.dmg, sin esto fallan todas las peticiones HTTPS.
from app.utils.ssl_cert import configure_ssl_certificates  # noqa: E402

configure_ssl_certificates()


def _run_reset_notification_helper() -> int:
    from app.notifications.reset_helper import run_reset_notification_helper

    return run_reset_notification_helper(sys.argv)


if "--notify-reset-helper" in sys.argv:
    raise SystemExit(_run_reset_notification_helper())

# Antes de importar PySide6/vlc: si a este equipo le faltan paquetes, se
# instalan solos en un entorno local y la app se reinicia una vez.
from app.utils.deps import ensure_dependencies  # noqa: E402

ensure_dependencies(Path(__file__).resolve())

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.core.pending_theme import pop_pending_theme  # noqa: E402
from app.core.settings import get_settings  # noqa: E402
from app.i18n import detect_system_language, is_rtl, set_language  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.utils.logging import setup_logging  # noqa: E402
from app.version import __version__  # noqa: E402

logger = logging.getLogger(__name__)


def _restore_compressed_data() -> None:
    """Reductor de espacio en disco: descomprime lo que haya en .zip.

    Se ejecuta siempre al arrancar: si la sesión anterior terminó con los
    datos comprimidos (o el usuario desactivó el reductor), las carátulas y
    las letras vuelven a estar disponibles.
    """
    from app.utils import disk_saver  # noqa: PLC0415 - import perezoso al arrancar

    try:
        restored = disk_saver.restore_app_data()
    except Exception as exc:  # noqa: BLE001 - nunca debe impedir el arranque
        logger.warning("Reductor de espacio: no se pudo restaurar: %s", exc)
        return
    if restored:
        logger.info("Reductor de espacio: restauradas %s", ", ".join(restored))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("PyAmp")
    app.setOrganizationName("PyAmp")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("pyamp")

    icon_path = Path(__file__).resolve().parent / "assets" / "logo.svg"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    # Idioma guardado (Ajustes → General) ANTES de construir la interfaz:
    # las versiones de los textos viven en app/i18n.py.
    settings = get_settings()
    # Cambio de tema pendiente (esperando en la RAM): se aplica ya y el
    # temporal se borra, nunca queda nada en disco.
    pending_theme = pop_pending_theme()
    if pending_theme:
        settings.theme_id = pending_theme
    if not settings.language_configured:
        settings.language = detect_system_language()
    language = settings.language
    set_language(language)
    # Los idiomas RTL (árabe) invierten toda la interfaz.
    app.setLayoutDirection(
        Qt.LayoutDirection.RightToLeft if is_rtl(language) else Qt.LayoutDirection.LeftToRight
    )

    log_file = setup_logging()
    logger.info(
        "PyAmp %s iniciando (Python %s, %s, log=%s)",
        __version__,
        platform.python_version(),
        platform.platform(),
        log_file,
    )

    # Reductor de espacio en disco: si la sesión anterior comprimió los datos
    # (carátulas y letras), se restauran antes de usarlos.
    _restore_compressed_data()

    window = MainWindow()
    window.show()
    QTimer.singleShot(400, window.show_welcome_if_needed)

    exit_code = app.exec()
    logger.info("PyAmp termina con código %d", exit_code)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
