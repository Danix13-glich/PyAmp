"""Certificados TLS para las versiones empaquetadas (AppImage, .exe y .dmg).

PyInstaller incluye su propio Python y OpenSSL, pero dentro del paquete no
siempre encuentra el almacén de certificados del sistema. Sin esto, todas las
conexiones HTTPS fallan con ``CERTIFICATE_VERIFY_FAILED``: búsqueda de letras,
radio online, búsqueda de canciones y descargas.

``certifi`` trae la lista pública de autoridades de certificación y es software
libre. Se apunta a esa lista antes de abrir la primera conexión, de modo que
OpenSSL, requests y yt-dlp usen los mismos certificados.
"""

from __future__ import annotations

import os
from pathlib import Path

#: Variables que OpenSSL, requests y curl/yt-dlp usan para localizar las CAs.
_ENV_VARS = ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE")


def certifi_bundle() -> str | None:
    """Ruta al archivo de certificados de certifi, o ``None`` si no existe."""
    try:
        import certifi
    except ImportError:
        return None
    try:
        path = str(certifi.where())
    except Exception:  # noqa: BLE001 - certifi roto no debe impedir el arranque
        return None
    return path if path and Path(path).is_file() else None


def configure_ssl_certificates() -> str | None:
    """Apunta las conexiones HTTPS al almacén de certifi.

    Devuelve la ruta usada o ``None`` si certifi no está disponible. Si el
    usuario ya definió una ruta válida, se respeta.
    """
    path = certifi_bundle()
    if path is None:
        return None
    for variable in _ENV_VARS:
        current = os.environ.get(variable, "")
        if current and Path(current).is_file():
            continue
        os.environ[variable] = path
    return path
