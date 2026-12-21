from __future__ import annotations

import contextlib
import os
import platform
import shlex
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from app.i18n import tr

APP_NAME = "PyAmp"
APP_ID = "pyamp"
MAC_APP_NAME = f"{APP_NAME}.app"
MAC_DEFAULTS_DOMAIN = "com.PyAmp.PyAmp"

_WINDOWS_REGISTRY_KEY = r"HKCU\Software\PyAmp"


@dataclass
class UninstallResult:

    ok: bool
    message: str = ""
    removed: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def _home() -> Path:
    return Path.home()


def _xdg_dir(variable: str, default: Path) -> Path:
    value = os.environ.get(variable)
    return Path(value) if value else default


def _unique(paths: list[Path]) -> list[Path]:
    seen: set[str] = set()
    unique: list[Path] = []
    for path in paths:
        key = str(path)
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def uninstall_targets(system: str | None = None) -> list[Path]:
    """Rutas que pertenecen a PyAmp; nunca incluye música ni el código fuente."""
    system = system or platform.system()
    home = _home()
    if system == "Linux":
        data_home = _xdg_dir("XDG_DATA_HOME", home / ".local" / "share")
        return _unique(
            [
                home / ".local" / "bin" / f"{APP_ID}.AppImage",
                home / ".local" / "bin" / APP_ID,
                home / ".local" / "share" / "applications" / f"{APP_ID}.desktop",
                home
                / ".local"
                / "share"
                / "icons"
                / "hicolor"
                / "scalable"
                / "apps"
                / f"{APP_ID}.svg",
                _xdg_dir("XDG_CONFIG_HOME", home / ".config") / APP_NAME,
                data_home / APP_NAME,
                home / ".local" / "share" / APP_NAME,
                _xdg_dir("XDG_CACHE_HOME", home / ".cache") / APP_NAME,
                _xdg_dir("XDG_STATE_HOME", home / ".local" / "state") / APP_NAME,
            ]
        )
    if system == "Windows":
        local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        roaming = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
        return _unique(
            [
                local / "Programs" / APP_NAME,
                roaming / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_NAME}.lnk",
                local / APP_NAME,
                roaming / APP_NAME,
                home / ".pyamp",
            ]
        )
    if system == "Darwin":
        return _unique(
            [
                home / "Applications" / MAC_APP_NAME,
                home / "Library" / "Application Support" / APP_NAME,
                home / "Library" / "Caches" / APP_NAME,
                home / "Library" / "Logs" / APP_NAME,
                home / "Library" / "Saved Application State" / f"{MAC_DEFAULTS_DOMAIN}.savedState",
                home / "Library" / "Preferences" / f"{MAC_DEFAULTS_DOMAIN}.plist",
            ]
        )
    return []


def _remove_path(path: Path) -> tuple[bool, bool]:
    """Devuelve (eliminado, falló). No considera error que no exista."""
    try:
        if path.is_symlink() or path.is_file():
            path.unlink()
            return True, False
        if path.is_dir():
            shutil.rmtree(path)
            return True, False
    except OSError:
        return False, True
    return False, False


def _refresh_linux_menu() -> None:
    home = _home()
    apps_dir = home / ".local" / "share" / "applications"
    icons_dir = home / ".local" / "share" / "icons" / "hicolor"
    commands: list[tuple[str, list[str]]] = [
        ("update-desktop-database", ["update-desktop-database", str(apps_dir)]),
        ("gtk-update-icon-cache", ["gtk-update-icon-cache", "-f", "-t", str(icons_dir)]),
        ("kbuildsycoca6", ["kbuildsycoca6", "--noincremental"]),
    ]
    for command, args in commands:
        if not shutil.which(command):
            continue
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(args, check=False, capture_output=True, timeout=20)


def _delete_macos_defaults() -> None:
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(
            ["defaults", "delete", MAC_DEFAULTS_DOMAIN],
            check=False,
            capture_output=True,
            timeout=20,
        )


def _delete_windows_registry() -> None:
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(
            ["reg", "delete", _WINDOWS_REGISTRY_KEY, "/f"],
            check=False,
            capture_output=True,
            timeout=20,
        )


def uninstall_application() -> UninstallResult:
    """Desinstala PyAmp y sus datos ocultos en el sistema actual."""
    system = platform.system()
    if system not in {"Linux", "Windows", "Darwin"}:
        return UninstallResult(ok=False, message=tr("Sistema operativo no compatible."))

    removed: list[str] = []
    failed: list[str] = []
    for path in uninstall_targets(system):
        was_removed, did_fail = _remove_path(path)
        if was_removed:
            removed.append(str(path))
        if did_fail:
            failed.append(str(path))

    if system == "Linux":
        _refresh_linux_menu()
    elif system == "Darwin":
        _delete_macos_defaults()
    else:
        _delete_windows_registry()

    if failed:
        return UninstallResult(
            ok=False,
            message=tr("No se pudo eliminar todo: {items}").format(items=", ".join(failed)),
            removed=removed,
            failed=failed,
        )
    if not removed:
        return UninstallResult(
            ok=True,
            message=tr("No se encontró ninguna instalación de PyAmp que eliminar."),
        )
    return UninstallResult(
        ok=True,
        message=tr("PyAmp se ha desinstalado. Se eliminaron {count} archivos o carpetas.").format(
            count=len(removed)
        ),
        removed=removed,
    )


def _ps_quote(value: Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _windows_script(targets: list[Path], pid: int) -> str:
    lines = [
        "$ErrorActionPreference = 'SilentlyContinue'",
        f"Wait-Process -Id {pid} -ErrorAction SilentlyContinue",
        "Start-Sleep -Seconds 1",
    ]
    lines.extend(
        f"Remove-Item -LiteralPath {_ps_quote(target)} -Recurse -Force "
        "-ErrorAction SilentlyContinue"
        for target in targets
    )
    lines.extend(
        [
            "Remove-Item -Path 'HKCU:\\Software\\PyAmp' -Recurse -Force "
            "-ErrorAction SilentlyContinue",
            "Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue",
        ]
    )
    return "\r\n".join(lines) + "\r\n"


def _unix_script(targets: list[Path], pid: int, system: str) -> str:
    home = _home()
    apps_dir = home / ".local" / "share" / "applications"
    icons_dir = home / ".local" / "share" / "icons" / "hicolor"
    lines = [
        "#!/bin/sh",
        f"while kill -0 {pid} 2>/dev/null; do sleep 1; done",
        "sleep 1",
    ]
    lines.extend(f"rm -rf -- {shlex.quote(str(target))}" for target in targets)
    if system == "Linux":
        lines.extend(
            [
                "if command -v update-desktop-database >/dev/null 2>&1; then "
                f"update-desktop-database {shlex.quote(str(apps_dir))} >/dev/null 2>&1 || true; fi",
                "if command -v gtk-update-icon-cache >/dev/null 2>&1; then "
                f"gtk-update-icon-cache -f -t {shlex.quote(str(icons_dir))} "
                ">/dev/null 2>&1 || true; fi",
                "if command -v kbuildsycoca6 >/dev/null 2>&1; then "
                "kbuildsycoca6 --noincremental >/dev/null 2>&1 || true; fi",
            ]
        )
    elif system == "Darwin":
        lines.append(f"defaults delete {shlex.quote(MAC_DEFAULTS_DOMAIN)} >/dev/null 2>&1 || true")
    lines.append('rm -f -- "$0"')
    return "\n".join(lines) + "\n"


def _write_script(content: str, suffix: str) -> Path:
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        prefix="pyamp-uninstall-",
        suffix=suffix,
        delete=False,
    ) as handle:
        handle.write(content)
        path = Path(handle.name)
    path.chmod(0o700)
    return path


def _launch_cleanup(system: str, targets: list[Path]) -> None:
    pid = os.getpid()
    if system == "Windows":
        script = _write_script(_windows_script(targets, pid), ".ps1")
        creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NO_WINDOW", 0
        )
        try:
            subprocess.Popen(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-WindowStyle",
                    "Hidden",
                    "-File",
                    str(script),
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
                creationflags=creationflags,
            )
        except OSError:
            with contextlib.suppress(OSError):
                script.unlink()
            raise
        return

    script = _write_script(_unix_script(targets, pid, system), ".sh")
    try:
        subprocess.Popen(
            ["/bin/sh", str(script)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        )
    except OSError:
        with contextlib.suppress(OSError):
            script.unlink()
        raise


def schedule_uninstall() -> UninstallResult:
    """Programa la limpieza cuando termine este proceso (la app en ejecución)."""
    system = platform.system()
    if system not in {"Linux", "Windows", "Darwin"}:
        return UninstallResult(ok=False, message=tr("Sistema operativo no compatible."))
    try:
        _launch_cleanup(system, uninstall_targets(system))
    except OSError as exc:
        return UninstallResult(
            ok=False,
            message=tr("No se pudo preparar la desinstalación: {error}").format(error=exc),
        )
    return UninstallResult(
        ok=True,
        message=tr("PyAmp se desinstalará al cerrar la aplicación."),
    )
