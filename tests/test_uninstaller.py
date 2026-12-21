from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.utils import uninstaller
from app.utils.uninstaller import UninstallResult


def _linux_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(uninstaller, "_home", lambda: home)
    monkeypatch.setattr(uninstaller.platform, "system", lambda: "Linux")
    for variable in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setattr(uninstaller, "_refresh_linux_menu", lambda: None)
    return home


def test_uninstall_application_linux_borra_pyamp_y_conserva_musica(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _linux_home(tmp_path, monkeypatch)
    installed = [
        home / ".local" / "bin" / "pyamp.AppImage",
        home / ".local" / "share" / "applications" / "pyamp.desktop",
        home / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "pyamp.svg",
    ]
    for path in installed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    data_dirs = [
        home / ".config" / "PyAmp",
        home / ".local" / "share" / "PyAmp",
        home / ".cache" / "PyAmp",
        home / ".local" / "state" / "PyAmp",
    ]
    for directory in data_dirs:
        directory.mkdir(parents=True)
        (directory / "dato.txt").write_text("x", encoding="utf-8")
    music = home / "Música" / "tema.mp3"
    music.parent.mkdir(parents=True)
    music.write_bytes(b"mp3")

    result = uninstaller.uninstall_application()

    assert result.ok is True
    assert result.failed == []
    assert len(result.removed) == 7
    for path in installed + data_dirs:
        assert not path.exists()
    assert music.read_bytes() == b"mp3"


def test_uninstall_application_sin_instalacion_es_correcto(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _linux_home(tmp_path, monkeypatch)

    result = uninstaller.uninstall_application()

    assert result.ok is True
    assert result.removed == []
    assert result.message


def test_uninstall_targets_linux_respeta_xdg_y_conserva_runtime_por_defecto(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _linux_home(tmp_path, monkeypatch)
    xdg_data = tmp_path / "xdg-data"
    xdg_config = tmp_path / "xdg-config"
    monkeypatch.setenv("XDG_DATA_HOME", str(xdg_data))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg_config))

    targets = uninstaller.uninstall_targets("Linux")

    assert xdg_data / "PyAmp" in targets
    assert xdg_config / "PyAmp" in targets
    assert home / ".local" / "share" / "PyAmp" in targets


def test_uninstall_targets_windows_simulado(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    local = tmp_path / "LocalAppData"
    roaming = tmp_path / "AppData"
    monkeypatch.setattr(uninstaller, "_home", lambda: home)
    monkeypatch.setattr(uninstaller.platform, "system", lambda: "Windows")
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setenv("APPDATA", str(roaming))

    targets = uninstaller.uninstall_targets("Windows")

    assert local / "Programs" / "PyAmp" in targets
    assert roaming / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "PyAmp.lnk" in targets
    assert local / "PyAmp" in targets
    assert roaming / "PyAmp" in targets
    assert home / ".pyamp" in targets
    assert all("Music" not in str(path) for path in targets)


def test_uninstall_application_windows_simulado_borra_accesos_y_datos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    local = tmp_path / "LocalAppData"
    roaming = tmp_path / "AppData"
    monkeypatch.setattr(uninstaller, "_home", lambda: home)
    monkeypatch.setattr(uninstaller.platform, "system", lambda: "Windows")
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setenv("APPDATA", str(roaming))
    registry_calls: list[bool] = []
    monkeypatch.setattr(
        uninstaller, "_delete_windows_registry", lambda: registry_calls.append(True)
    )

    program = local / "Programs" / "PyAmp" / "pyamp.exe"
    shortcut = roaming / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "PyAmp.lnk"
    data = local / "PyAmp"
    for path in (program, shortcut, data / "biblioteca.db"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    music = home / "Music" / "tema.mp3"
    music.parent.mkdir(parents=True)
    music.write_bytes(b"mp3")

    result = uninstaller.uninstall_application()

    assert result.ok is True
    assert registry_calls == [True]
    assert not program.parent.exists()
    assert not shortcut.exists()
    assert not data.exists()
    assert music.read_bytes() == b"mp3"


def test_uninstall_application_macos_simulado_borra_app_y_datos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(uninstaller, "_home", lambda: home)
    monkeypatch.setattr(uninstaller.platform, "system", lambda: "Darwin")
    defaults_calls: list[bool] = []
    monkeypatch.setattr(uninstaller, "_delete_macos_defaults", lambda: defaults_calls.append(True))

    paths = [
        home / "Applications" / "PyAmp.app" / "Contents" / "MacOS" / "pyamp",
        home / "Library" / "Application Support" / "PyAmp" / "biblioteca.db",
        home / "Library" / "Caches" / "PyAmp" / "cache.bin",
        home / "Library" / "Logs" / "PyAmp" / "pyamp.log",
        home / "Library" / "Saved Application State" / "com.PyAmp.PyAmp.savedState" / "state.bin",
        home / "Library" / "Preferences" / "com.PyAmp.PyAmp.plist",
    ]
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    music = home / "Music" / "tema.mp3"
    music.parent.mkdir(parents=True)
    music.write_bytes(b"mp3")

    result = uninstaller.uninstall_application()

    assert result.ok is True
    assert defaults_calls == [True]
    for path in paths:
        assert not path.exists()
    assert not (home / "Applications" / "PyAmp.app").exists()
    assert music.read_bytes() == b"mp3"


def _fake_popen(calls: list[tuple[list[str], dict[str, object]]]) -> object:
    def popen(args: list[str], **kwargs: object) -> object:
        calls.append((args, kwargs))
        return object()

    return popen


@pytest.mark.parametrize("system", ["Linux", "Darwin"])
def test_schedule_uninstall_unix_simulado(
    system: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(uninstaller, "_home", lambda: home)
    monkeypatch.setattr(uninstaller.platform, "system", lambda: system)
    for variable in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
        monkeypatch.delenv(variable, raising=False)
    calls: list[tuple[list[str], dict[str, object]]] = []
    monkeypatch.setattr(uninstaller.subprocess, "Popen", _fake_popen(calls))

    result = uninstaller.schedule_uninstall()

    assert result.ok is True
    args, kwargs = calls[0]
    script = Path(args[1])
    try:
        content = script.read_text(encoding="utf-8")
        assert args[0] == "/bin/sh"
        assert kwargs["start_new_session"] is True
        assert kwargs["stdin"] is subprocess.DEVNULL
        assert f"while kill -0 {os.getpid()}" in content
        assert 'rm -f -- "$0"' in content
        expected = (
            home / ".local" / "share" / "applications" / "pyamp.desktop"
            if system == "Linux"
            else home / "Applications" / "PyAmp.app"
        )
        target = shlex.quote(str(expected))
        assert f"rm -rf -- {target}" in content
        if system == "Linux":
            assert "update-desktop-database" in content
            assert "gtk-update-icon-cache" in content
        else:
            assert "defaults delete com.PyAmp.PyAmp" in content
            assert not (home / "Applications" / "PyAmp.app").exists()
    finally:
        script.unlink(missing_ok=True)


def test_schedule_uninstall_windows_simulado(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    local = tmp_path / "LocalAppData"
    roaming = tmp_path / "AppData"
    monkeypatch.setattr(uninstaller, "_home", lambda: home)
    monkeypatch.setattr(uninstaller.platform, "system", lambda: "Windows")
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setenv("APPDATA", str(roaming))
    calls: list[tuple[list[str], dict[str, object]]] = []
    monkeypatch.setattr(uninstaller.subprocess, "Popen", _fake_popen(calls))

    result = uninstaller.schedule_uninstall()

    assert result.ok is True
    args, kwargs = calls[0]
    script = Path(args[-1])
    try:
        content = script.read_text(encoding="utf-8")
        assert args[0] == "powershell"
        assert "-ExecutionPolicy" in args
        assert "Bypass" in args
        assert "creationflags" in kwargs
        assert f"Wait-Process -Id {os.getpid()}" in content
        assert "Remove-Item -LiteralPath" in content
        assert str(local / "Programs" / "PyAmp") in content
        assert r"Remove-Item -Path 'HKCU:\Software\PyAmp'" in content
        assert "Remove-Item -LiteralPath $PSCommandPath" in content
    finally:
        script.unlink(missing_ok=True)


def test_schedule_uninstall_falla_si_no_puede_lanzar_ayuda(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _linux_home(tmp_path, monkeypatch)

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("sin permisos")

    monkeypatch.setattr(uninstaller.subprocess, "Popen", fail)

    result = uninstaller.schedule_uninstall()

    assert result.ok is False
    assert "sin permisos" in result.message


def test_uninstall_script_raiz_es_ejecutable_y_no_toca_musica() -> None:
    root = Path(__file__).resolve().parents[1]
    script = root / "uninstall.py"
    assert script.is_file()
    if sys.platform != "win32":
        assert script.stat().st_mode & 0o111


def test_main_window_programa_desinstalacion_y_cierra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.ui import main_window as main_window_module
    from app.ui.main_window import MainWindow

    calls: list[object] = []
    window = SimpleNamespace(
        _uninstall_pending=False,
        statusBar=lambda: SimpleNamespace(showMessage=lambda text: calls.append(("status", text))),
        _quit_after_uninstall=lambda: calls.append("quit"),
    )
    monkeypatch.setattr(
        uninstaller,
        "schedule_uninstall",
        lambda: UninstallResult(ok=True, message="programado"),
    )
    monkeypatch.setattr(
        main_window_module.QTimer,
        "singleShot",
        lambda delay, callback: calls.append(("timer", delay, callback)),
    )

    MainWindow._on_uninstall_requested(window)  # type: ignore[arg-type]

    assert window._uninstall_pending is True
    assert calls[0][0] == "status"
    assert calls[1][0] == "timer"
    assert calls[1][1] == 0


def test_main_window_no_cierra_si_falla_programar_desinstalacion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.ui import main_window as main_window_module
    from app.ui.main_window import MainWindow

    warnings: list[tuple[object, ...]] = []
    window = SimpleNamespace(_uninstall_pending=False)
    monkeypatch.setattr(
        uninstaller,
        "schedule_uninstall",
        lambda: UninstallResult(ok=False, message="no se pudo"),
    )
    monkeypatch.setattr(
        main_window_module.QMessageBox,
        "warning",
        lambda *args: warnings.append(args),
    )

    MainWindow._on_uninstall_requested(window)  # type: ignore[arg-type]

    assert window._uninstall_pending is False
    assert len(warnings) == 1
    assert warnings[0][-1] == "no se pudo"
