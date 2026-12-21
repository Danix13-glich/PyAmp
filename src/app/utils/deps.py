from __future__ import annotations

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.request import urlopen

#: Versión de VLC que se descarga en Windows si no hay ninguna instalada.
VLC_WINDOWS_URL = "https://download.videolan.org/pub/videolan/vlc/3.0.21/win64/vlc-3.0.21-win64.zip"


@dataclass(frozen=True)
class Dependency:
    """Módulo importable, paquete de pip y versión mínima aceptada."""

    module: str
    package: str
    minimum: str

    @property
    def spec(self) -> str:
        return f"{self.package}>={self.minimum}"


#: Dependencias que necesita la aplicación en cualquier plataforma.
_BASE_REQUIREMENTS = (
    Dependency("PySide6", "PySide6", "6.6"),
    Dependency("vlc", "python-vlc", "3.0"),
    Dependency("mutagen", "mutagen", "1.47"),
    Dependency("numpy", "numpy", "1.26"),
    Dependency("requests", "requests", "2.31"),
    Dependency("certifi", "certifi", "2024.2.2"),
    Dependency("yt_dlp", "yt-dlp", "2024.4.9"),
    Dependency("imageio_ffmpeg", "imageio-ffmpeg", "0.5.1"),
)


def _data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Local") / "PyAmp"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "PyAmp"
    base = os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "PyAmp"


def requirements() -> list[Dependency]:
    items = list(_BASE_REQUIREMENTS)
    if sys.platform.startswith("linux"):
        items.append(Dependency("dbus_next", "dbus-next", "0.2.3"))
    elif sys.platform == "win32":
        items.extend(
            (
                Dependency("plyer", "plyer", "2.1.0"),
                Dependency("windows_toasts", "windows-toasts", "1.0.0"),
            )
        )
    elif sys.platform == "darwin":
        items.extend(
            (
                Dependency("plyer", "plyer", "2.1.0"),
                Dependency("pync", "pync", "2.0.3"),
            )
        )
    return items


def _module_present(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _installed_version(dependency: Dependency) -> str | None:
    if not _module_present(dependency.module):
        return None
    try:
        return importlib.metadata.version(dependency.package)
    except importlib.metadata.PackageNotFoundError:
        return None
    except Exception:  # noqa: BLE001 - metadatos dañados de un paquete local
        return None


def missing_modules() -> list[str]:
    return [
        dependency.module for dependency in requirements() if not _module_present(dependency.module)
    ]


def _version_key(version: str) -> tuple[int, ...]:
    """Compara versiones por sus números: 6.10 > 6.6 y 2024.10 > 2024.9."""
    return tuple(int(part) for part in re.findall(r"\d+", version))


def _satisfies(version: str | None, minimum: str) -> bool:
    if not version:
        return False
    return _version_key(version) >= _version_key(minimum)


def _versions_for_current(
    dependencies: Iterable[Dependency] | None = None,
) -> dict[str, str | None]:
    items = list(dependencies or requirements())
    return {dependency.package: _installed_version(dependency) for dependency in items}


def _versions_for_python(
    python: str | Path, dependencies: Iterable[Dependency] | None = None
) -> dict[str, str | None]:
    """Lee versiones en otro intérprete sin importar la aplicación."""
    items = list(dependencies or requirements())
    if _same_executable(python, sys.executable):
        return _versions_for_current(items)
    script = (
        "import importlib.metadata, importlib.util, json, sys\n"
        "items = json.loads(sys.argv[1])\n"
        "result = {}\n"
        "for module, package in items:\n"
        "    try:\n"
        "        found = importlib.util.find_spec(module) is not None\n"
        "    except Exception:\n"
        "        found = False\n"
        "    if not found:\n"
        "        result[package] = None\n"
        "        continue\n"
        "    try:\n"
        "        result[package] = importlib.metadata.version(package)\n"
        "    except Exception:\n"
        "        result[package] = None\n"
        "print(json.dumps(result))\n"
    )
    payload = json.dumps([[d.module, d.package] for d in items])
    try:
        completed = subprocess.run(
            [str(python), "-c", script, payload],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return {dependency.package: None for dependency in items}
    if completed.returncode != 0:
        return {dependency.package: None for dependency in items}
    try:
        data = json.loads(completed.stdout)
    except (TypeError, ValueError):
        return {dependency.package: None for dependency in items}
    if not isinstance(data, dict):
        return {dependency.package: None for dependency in items}
    return {
        str(package): (str(version) if version is not None else None)
        for package, version in data.items()
    }


def _same_executable(first: str | Path, second: str | Path) -> bool:
    """Compara rutas sin resolver enlaces: el python del venv apunta al del sistema."""
    return os.path.normcase(os.path.abspath(str(first))) == os.path.normcase(
        os.path.abspath(str(second))
    )


def pending_dependencies(
    versions: dict[str, str | None] | None = None,
) -> list[Dependency]:
    """Paquetes ausentes o con una versión menor que la mínima."""
    installed = versions if versions is not None else _versions_for_current()
    return [
        dependency
        for dependency in requirements()
        if not _satisfies(installed.get(dependency.package), dependency.minimum)
    ]


def requirements_file() -> Path | None:
    candidate = Path(__file__).resolve().parents[3] / "requirements.txt"
    return candidate if candidate.is_file() else None


def venv_dir() -> Path:
    return _data_dir() / "runtime"


def venv_python() -> Path:
    if sys.platform == "win32":
        return venv_dir() / "Scripts" / "python.exe"
    return venv_dir() / "bin" / "python"


def runtime_manifest_file() -> Path:
    return _data_dir() / "runtime.json"


def _requirements_signature() -> str:
    specs = "\n".join(dependency.spec for dependency in requirements())
    return hashlib.sha256(specs.encode("utf-8")).hexdigest()


def read_runtime_manifest() -> dict[str, Any]:
    path = runtime_manifest_file()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _runtime_python_from_manifest() -> Path | None:
    raw = read_runtime_manifest().get("python")
    if not isinstance(raw, str) or not raw:
        return None
    candidate = Path(raw)
    return candidate if candidate.is_file() else None


def _managed_python() -> Path:
    """Runtime guardado; si no hay manifiesto válido, la ruta estándar."""
    return _runtime_python_from_manifest() or venv_python()


def save_runtime_manifest(python: str | Path, versions: dict[str, str | None]) -> None:
    path = runtime_manifest_file()
    payload = {
        "python": str(python),
        "versions": versions,
        "requirements": _requirements_signature(),
        "updated": time.time(),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        temporary.replace(path)
    except OSError as exc:
        print(f"PyAmp: no se pudo guardar el manifiesto del runtime ({exc})", flush=True)


def _install_command(
    python: str | Path,
    pending: Iterable[Dependency],
    extra: list[str] | None = None,
) -> list[str]:
    command = [str(python), "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]
    if extra:
        command.extend(extra)
    command.extend(dependency.spec for dependency in pending)
    return command


def _run_console(command: list[str]) -> bool:
    print("PyAmp: instalando dependencias que faltan…", flush=True)
    print("  " + " ".join(command), flush=True)
    try:
        return subprocess.run(command, check=False).returncode == 0
    except OSError as exc:
        print(f"PyAmp: no se pudo ejecutar pip ({exc})", flush=True)
        return False


def _gui_available() -> bool:
    if os.environ.get("PYAMP_BOOTSTRAP_GUI") == "0":
        return False
    if sys.platform.startswith("linux"):
        return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    return True


def _pip_detail(line: str, detail: Any, status: Any, result: dict[str, Any]) -> None:
    text = line.strip()
    if not text:
        return
    if text.startswith("Collecting "):
        package = text[len("Collecting ") :].split(" from ", 1)[0].strip()
        detail.set(f"Paquete actual: {package}")
    elif text.startswith(("Downloading ", "Using cached ")):
        detail.set(text)
    elif text.startswith("Installing collected packages:"):
        packages = text.split(":", 1)[1].strip()
        detail.set(f"Instalando: {packages}")
    elif text.startswith("Successfully installed "):
        packages = text.split(" ", 2)[2].strip()
        detail.set(f"Instalados: {packages}")
    elif text.startswith("ERROR:") or "error" in text.lower():
        result["error"] = text
        status.set(text)


def _run_with_progress(command: list[str], pending: list[Dependency]) -> bool:
    """Barra previa a Qt. Si Tk no está disponible, vuelve a la consola."""
    try:
        import tkinter as tk
        from tkinter import ttk
    except Exception:  # noqa: BLE001 - instalación de Python sin Tk
        return _run_console(command)

    try:
        root = tk.Tk()
    except Exception:  # noqa: BLE001 - sin pantalla o sin Tk funcional
        return _run_console(command)

    root.title("PyAmp")
    root.resizable(False, False)
    root.protocol("WM_DELETE_WINDOW", lambda: None)
    width, height = 560, 190
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    root.geometry(f"{width}x{height}+{(screen_width - width) // 2}+{(screen_height - height) // 2}")

    frame = tk.Frame(root, padx=22, pady=18)
    frame.pack(fill="both", expand=True)
    tk.Label(
        frame,
        text="Descargando paquetes…",
        font=("TkDefaultFont", 13, "bold"),
        anchor="w",
    ).pack(fill="x")
    tk.Label(
        frame,
        text=f"Se instalarán {len(pending)} componente(s) que faltan o están desactualizados.",
        anchor="w",
    ).pack(fill="x", pady=(4, 12))
    bar = ttk.Progressbar(frame, mode="indeterminate", length=width - 44)
    bar.pack(fill="x")
    detail = tk.StringVar(value="Revisando paquetes…")
    tk.Label(frame, textvariable=detail, anchor="w", justify="left", wraplength=width - 60).pack(
        fill="x", pady=(8, 0)
    )
    status = tk.StringVar(value="")
    tk.Label(frame, textvariable=status, anchor="w", justify="left", wraplength=width - 60).pack(
        fill="x", pady=(4, 0)
    )

    messages: queue.Queue[tuple[str, str]] = queue.Queue()
    result: dict[str, Any] = {"finished": False, "code": 1, "error": ""}
    environment = os.environ.copy()
    environment["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    environment["PYTHONUNBUFFERED"] = "1"

    def worker() -> None:
        process: subprocess.Popen[str] | None = None
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=environment,
            )
            if process.stdout is not None:
                for line in process.stdout:
                    messages.put(("line", line.rstrip()))
            messages.put(("done", str(process.wait())))
        except Exception as exc:  # noqa: BLE001 - se muestra al usuario
            messages.put(("error", str(exc)))
        finally:
            if process is not None and process.stdout is not None:
                process.stdout.close()

    def poll() -> None:
        if not result["finished"]:
            while True:
                try:
                    kind, payload = messages.get_nowait()
                except queue.Empty:
                    break
                if kind == "line":
                    _pip_detail(payload, detail, status, result)
                elif kind == "done":
                    result["finished"] = True
                    result["code"] = int(payload)
                else:
                    result["finished"] = True
                    result["code"] = 1
                    result["error"] = payload
            if result["finished"]:
                bar.stop()
                bar.configure(mode="determinate", maximum=100)
                if int(result["code"]) == 0:
                    bar["value"] = 100
                    status.set("Paquetes instalados. Abriendo PyAmp…")
                    root.after(700, root.destroy)
                else:
                    detail.set(str(result["error"] or "pip terminó con error"))
                    status.set("No se pudieron instalar los paquetes.")
                    tk.Button(frame, text="Cerrar", command=root.destroy).pack(
                        anchor="e", pady=(12, 0)
                    )
                return
        root.after(120, poll)

    bar.start(15)
    threading.Thread(target=worker, daemon=True, name="pyamp-pip").start()
    root.after(120, poll)
    root.mainloop()
    return int(result["code"]) == 0


def _install_packages(
    python: str | Path,
    pending: list[Dependency],
    extra: list[str] | None = None,
) -> bool:
    if not pending:
        return True
    command = _install_command(python, pending, extra)
    if _gui_available():
        return _run_with_progress(command, pending)
    return _run_console(command)


def _create_runtime() -> bool:
    target = venv_python()
    if target.is_file():
        return True
    print("PyAmp: creando entorno local en " + str(venv_dir()), flush=True)
    try:
        venv_dir().parent.mkdir(parents=True, exist_ok=True)
        completed = subprocess.run(
            [sys.executable, "-m", "venv", str(venv_dir())],
            check=False,
        )
    except OSError as exc:
        print(f"PyAmp: no se pudo crear el entorno local ({exc})", flush=True)
        return False
    return completed.returncode == 0 and target.is_file()


def _current_is_managed() -> bool:
    return Path(sys.prefix).resolve() == venv_dir().resolve()


def _exec_runtime(python: str | Path, script: Path) -> bool:
    print("PyAmp: usando el entorno local " + str(python), flush=True)
    try:
        os.execv(str(python), [str(python), str(script), *sys.argv[1:]])
    except OSError as exc:
        print(f"PyAmp: no se pudo reiniciar con el entorno local ({exc})", flush=True)
        return False
    return True


def _ensure_windows_vlc() -> None:
    # En Windows el paquete python-vlc no incluye libVLC: si no hay VLC
    # instalado se descarga una copia portátil junto a los datos de PyAmp.
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return
    if os.environ.get("PYTHON_VLC_LIB_PATH"):
        return
    installed = [
        Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "VideoLAN" / "VLC",
        Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "VideoLAN" / "VLC",
    ]
    if any((folder / "libvlc.dll").is_file() for folder in installed):
        return
    target = _data_dir() / "vlc"
    library = target / "libvlc.dll"
    if not library.is_file():
        archive = _data_dir() / "vlc.zip"
        try:
            _data_dir().mkdir(parents=True, exist_ok=True)
            print("PyAmp: descargando VLC para el análisis y la reproducción…", flush=True)
            with urlopen(VLC_WINDOWS_URL, timeout=120) as response:
                archive.write_bytes(response.read())
            with zipfile.ZipFile(archive) as bundle:
                root = next((n for n in bundle.namelist() if n.endswith("/libvlc.dll")), "")
                prefix = root[: -len("libvlc.dll")]
                for name in bundle.namelist():
                    if not name.startswith(prefix) or name.endswith("/"):
                        continue
                    relative = name[len(prefix) :]
                    destination = target / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(name) as source, destination.open("wb") as output:
                        output.write(source.read())
            archive.unlink(missing_ok=True)
        except Exception as exc:  # noqa: BLE001 - sin red o sin permisos
            print(f"PyAmp: no se pudo descargar VLC ({exc})", flush=True)
            return
    if library.is_file():
        os.environ.setdefault("PYTHON_VLC_LIB_PATH", str(library))
        plugins = target / "plugins"
        if plugins.is_dir():
            os.environ.setdefault("VLC_PLUGIN_PATH", str(plugins))


def ensure_dependencies(script: Path) -> None:
    """Instala solo lo que falta y reutiliza el entorno gestionado."""
    if getattr(sys, "frozen", False):
        return
    _ensure_windows_vlc()
    dependencies = requirements()

    if _current_is_managed():
        versions = _versions_for_current(dependencies)
        pending = pending_dependencies(versions)
        if pending:
            if not _install_packages(sys.executable, pending):
                print("PyAmp: no se pudieron actualizar las dependencias.", flush=True)
                return
            versions = _versions_for_current(dependencies)
        if not pending_dependencies(versions):
            save_runtime_manifest(sys.executable, versions)
        return

    if sys.prefix != sys.base_prefix:
        # El usuario ya está en un venv de desarrollo: se respeta.
        pending = pending_dependencies(_versions_for_current(dependencies))
        if pending:
            _install_packages(sys.executable, pending)
        return

    managed = _managed_python()
    managed_pending: list[Dependency] = []
    if managed.is_file():
        managed_pending = pending_dependencies(_versions_for_python(managed, dependencies))
        if not managed_pending:
            versions = _versions_for_python(managed, dependencies)
            save_runtime_manifest(managed, versions)
            if _exec_runtime(managed, script):
                return

    system_pending = pending_dependencies(_versions_for_current(dependencies))
    if not system_pending:
        return
    print(
        "PyAmp: faltan dependencias: "
        + ", ".join(dependency.module for dependency in system_pending),
        flush=True,
    )

    if managed.is_file():
        print(
            "PyAmp: actualizando el entorno local ("
            + ", ".join(d.package for d in managed_pending)
            + ")",
            flush=True,
        )
        if _install_packages(managed, managed_pending):
            versions = _versions_for_python(managed, dependencies)
            if not pending_dependencies(versions):
                save_runtime_manifest(managed, versions)
                if _exec_runtime(managed, script):
                    return

    if not managed.is_file() and _create_runtime():
        runtime_pending = pending_dependencies(_versions_for_python(venv_python(), dependencies))
        if _install_packages(venv_python(), runtime_pending):
            versions = _versions_for_python(venv_python(), dependencies)
            if not pending_dependencies(versions):
                save_runtime_manifest(venv_python(), versions)
                if _exec_runtime(venv_python(), script):
                    return

    # Último recurso en distribuciones que bloquean pip del sistema.
    if _install_packages(
        sys.executable,
        system_pending,
        ["--user", "--break-system-packages"],
    ):
        import site

        user_site = site.getusersitepackages()
        if user_site not in sys.path:
            sys.path.append(user_site)
