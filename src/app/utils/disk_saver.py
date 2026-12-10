"""Reductor de espacio en disco: comprime datos y artefactos en .zip.

El ciclo es sencillo y reversible:

- **Al cerrar PyAmp** (si el reductor está activo, que lo está por defecto) se
  comprimen los datos de la app que solo hacen falta mientras suena (carátulas
  y letras) y las cachés de desarrollo.
- **Al arrancar** se descomprime lo que haga falta y, al volver a cerrar, se
  vuelve a comprimir.
- **`build` y `dist`** (190 MB) no se comprimen: son binarios ya comprimidos y
  solo ahorrarían ~3 MB costando 11 segundos. Se ofrecen para eliminarlos desde
  Ajustes → Avanzado (se regeneran al compilar).

Si algo falla a mitad, los .zip originales no se tocan: la compresión se hace
en un temporal y solo se borra el original tras verificar el .zip.
"""

from __future__ import annotations

import logging
import shutil
import zipfile
from pathlib import Path

from app.utils.paths import COVERS_DIR, LYRICS_DIR

logger = logging.getLogger(__name__)

#: Datos de la app que solo se necesitan mientras PyAmp está en marcha.
#: Se comprimen al salir y se descomprimen al entrar.
APP_ZIP_TARGETS: tuple[Path, ...] = (COVERS_DIR, LYRICS_DIR)

#: Cachés de desarrollo: comprimen muy bien (p. ej. 21 MB → 2 MB) y la app
#: nunca las necesita en runtime, así que entran en el ciclo automático.
PROJECT_ZIP_TARGETS: tuple[str, ...] = (
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
)

#: Carpetas grandes que la app nunca necesita y que se regeneran solas al
#: compilar. Comprimirlas no compensa (son binarios ya comprimidos: 190 MB
#: solo ahorran ~3 MB y cuestan 11 s), así que se ofrecen para eliminarlas.
HEAVY_TARGETS: tuple[str, ...] = ("build", "dist")

#: Tamaño mínimo (bytes) que consideramos "merece la pena" comprimir.
MIN_COMPRESS_BYTES = 64 * 1024


def project_root() -> Path | None:
    """Carpeta del proyecto de desarrollo (None cuando corre empaquetado)."""
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyamp.spec").is_file():
            return parent
    return None


def dir_size(path: Path) -> int:
    total = 0
    if not path.is_dir():
        return 0
    for item in path.rglob("*"):
        try:
            if item.is_file() and not item.is_symlink():
                total += item.stat().st_size
        except OSError:  # fichero desaparecido mientras recorremos
            continue
    return total


def path_size(path: Path) -> int:
    """Tamaño en disco de una carpeta (o de su .zip si ya está comprimida)."""
    if path.is_dir():
        return dir_size(path)
    archive = archive_for(path)
    if archive.is_file():
        return archive.stat().st_size
    if path.is_file():
        return path.stat().st_size
    return 0


def archive_for(path: Path) -> Path:
    return path.with_name(f"{path.name}.zip")


def is_compressed(path: Path) -> bool:
    return archive_for(path).is_file()


def _is_empty_dir(path: Path) -> bool:
    """Carpeta creada pero sin contenido (la crea `ensure_app_dirs` al arrancar)."""
    return path.is_dir() and not any(path.iterdir())


def _compress(path: Path) -> Path | None:
    """Comprime ``path`` en ``<path>.zip`` y borra el original. None si falla."""
    if not path.is_dir() or path.is_symlink():
        return None
    archive = archive_for(path)
    temp = archive.with_name(f"{archive.name}.tmp")
    try:
        temp.unlink(missing_ok=True)
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for item in sorted(path.rglob("*")):
                if item.is_dir() or item.is_symlink():
                    continue
                zf.write(item, item.relative_to(path))
    except (OSError, zipfile.BadZipFile) as exc:
        logger.warning("No se pudo comprimir %s: %s", path, exc)
        temp.unlink(missing_ok=True)
        return None
    try:
        with zipfile.ZipFile(temp) as zf:
            if zf.testzip() is not None:  # verifica la integridad
                raise zipfile.BadZipFile("zip corrupto")
        temp.replace(archive)
        shutil.rmtree(path, ignore_errors=True)
    except (OSError, zipfile.BadZipFile) as exc:
        logger.warning("No se pudo validar %s: %s", temp, exc)
        temp.unlink(missing_ok=True)
        return None
    logger.info("Comprimido %s → %s", path, archive.name)
    return archive


def _extract(archive: Path) -> Path | None:
    """Extrae ``<path>.zip`` y borra el .zip. None si falla."""
    if not archive.is_file() or not archive.name.endswith(".zip"):
        return None
    target = archive.with_name(archive.name[: -len(".zip")])
    try:
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(target)
    except (OSError, zipfile.BadZipFile) as exc:
        logger.warning("No se pudo descomprimir %s: %s", archive, exc)
        return None
    archive.unlink(missing_ok=True)
    logger.info("Descomprimido %s", archive.name)
    return target


# --------------------------------------------------------------- datos app
def restore_app_data(targets: tuple[Path, ...] = APP_ZIP_TARGETS) -> list[str]:
    """Descomprime los .zip de datos si existen. Devuelve lo restaurado."""
    restored: list[str] = []
    for path in targets:
        archive = archive_for(path)
        if not archive.is_file():
            continue
        # Si ya hay datos sin comprimir, no se pisan. La carpeta vacía que
        # `ensure_app_dirs()` crea al arrancar (antes de restaurar) no cuenta:
        # sin este matiz el .zip se quedaba sin descomprimir nunca.
        if path.exists() and not _is_empty_dir(path):
            continue
        if _extract(archive) is not None:
            restored.append(path.name)
    return restored


def compress_app_data(targets: tuple[Path, ...] = APP_ZIP_TARGETS) -> int:
    """Comprime los datos de la app. Devuelve los bytes que de verdad se ahorran."""
    freed = 0
    for path in targets:
        if not path.is_dir():
            continue
        size = dir_size(path)
        if size < MIN_COMPRESS_BYTES:
            continue
        archive = _compress(path)
        if archive is not None:
            freed += max(0, size - archive.stat().st_size)
    return freed


# --------------------------------------------------------- proyecto (dev)
def project_report(root: Path | None = None) -> list[tuple[str, int]]:
    """(nombre, tamaño) de cada carpeta pesada del proyecto sin comprimir."""
    base = root or project_root()
    if base is None:
        return []
    report: list[tuple[str, int]] = []
    for name in PROJECT_ZIP_TARGETS:
        path = base / name
        if path.is_dir():
            report.append((name, dir_size(path)))
    return report


def compress_project(root: Path | None = None) -> int:
    base = root or project_root()
    if base is None:
        return 0
    freed = 0
    for name in PROJECT_ZIP_TARGETS:
        path = base / name
        if not path.is_dir():
            continue
        size = dir_size(path)
        if size < MIN_COMPRESS_BYTES:
            continue
        archive = _compress(path)
        if archive is not None:
            freed += max(0, size - archive.stat().st_size)
    return freed


def heavy_report(root: Path | None = None) -> list[tuple[str, int]]:
    """(nombre, tamaño) de las carpetas de compilación, si existen."""
    base = root or project_root()
    if base is None:
        return []
    report: list[tuple[str, int]] = []
    for name in HEAVY_TARGETS:
        path = base / name
        if path.is_dir():
            report.append((name, dir_size(path)))
    return report


def remove_heavy(root: Path | None = None) -> int:
    """Elimina ``build`` y ``dist`` (se regeneran al compilar). Devuelve lo ahorrado."""
    base = root or project_root()
    if base is None:
        return 0
    freed = 0
    for name in HEAVY_TARGETS:
        path = base / name
        if not path.is_dir() or path.is_symlink():
            continue
        freed += dir_size(path)
        shutil.rmtree(path, ignore_errors=True)
        logger.info("Eliminada %s", path)
    return freed


def restore_project(root: Path | None = None) -> int:
    """Repite los .zip del proyecto (por si se vuelve a compilar o testear)."""
    base = root or project_root()
    if base is None:
        return 0
    restored = 0
    for name in PROJECT_ZIP_TARGETS:
        archive = archive_for(base / name)
        if archive.is_file() and _extract(archive) is not None:
            restored += 1
    return restored


def pending_archives(root: Path | None = None) -> list[str]:
    """Nombres de los .zip pendientes de restaurar (proyecto + datos)."""
    names: list[str] = []
    base = root or project_root()
    if base is not None:
        for name in PROJECT_ZIP_TARGETS:
            if archive_for(base / name).is_file():
                names.append(name)
    for path in APP_ZIP_TARGETS:
        if archive_for(path).is_file():
            names.append(path.name)
    return names


def human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            break
        value /= 1024
    return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
