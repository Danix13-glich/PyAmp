#!/usr/bin/env python3
"""Desinstala PyAmp y todos sus datos ocultos sin tocar la música del usuario.

Uso: cierra PyAmp y ejecuta ``python3 uninstall.py`` desde la carpeta del proyecto.
También se puede desinstalar desde Ajustes → General → Información → Desinstalar PyAmp.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from app.utils.uninstaller import uninstall_application  # noqa: E402


def main() -> int:
    result = uninstall_application()
    print(result.message)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
