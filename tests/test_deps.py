from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.utils import deps


def _satisfied_versions() -> dict[str, str | None]:
    return {dependency.package: dependency.minimum for dependency in deps.requirements()}


def test_missing_modules_is_empty_in_dev_environment() -> None:
    assert deps.missing_modules() == []


def test_version_key_orders_numeric_parts() -> None:
    assert deps._version_key("6.10.0") > deps._version_key("6.6")
    assert deps._version_key("2024.10") > deps._version_key("2024.9")


def test_pending_dependencies_ignores_satisfied_versions() -> None:
    assert deps.pending_dependencies(_satisfied_versions()) == []


def test_pending_dependencies_flags_missing_and_old_packages() -> None:
    dependencies = deps.requirements()
    versions = _satisfied_versions()
    versions[dependencies[0].package] = None
    versions[dependencies[1].package] = "0.1"

    pending = deps.pending_dependencies(versions)

    assert [dependency.package for dependency in pending] == [
        dependencies[0].package,
        dependencies[1].package,
    ]


def test_install_command_contains_only_pending_specs() -> None:
    pending = [
        deps.Dependency("first_module", "first-package", "1.2"),
        deps.Dependency("second_module", "second-package", "2.0"),
    ]

    command = deps._install_command("/python", pending)

    assert command[-2:] == ["first-package>=1.2", "second-package>=2.0"]
    assert "-r" not in command


def test_ensure_dependencies_does_nothing_when_frozen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[bool] = []
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(deps, "_ensure_windows_vlc", lambda: called.append(True))
    monkeypatch.setattr(deps, "_install_packages", lambda *args, **kwargs: pytest.fail("pip"))

    deps.ensure_dependencies(Path("main.py"))

    assert called == []


def test_ensure_dependencies_only_checks_vlc_when_all_present(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    called: list[bool] = []
    monkeypatch.setattr(deps, "_current_is_managed", lambda: False)
    monkeypatch.setattr(sys, "prefix", sys.base_prefix)
    monkeypatch.setattr(deps, "_managed_python", lambda: tmp_path / "missing-python")
    monkeypatch.setattr(
        deps,
        "_versions_for_current",
        lambda dependencies=None: _satisfied_versions(),
    )
    monkeypatch.setattr(deps, "_ensure_windows_vlc", lambda: called.append(True))
    monkeypatch.setattr(deps, "_install_packages", lambda *args, **kwargs: pytest.fail("pip"))

    deps.ensure_dependencies(Path("main.py"))

    assert called == [True]


def test_ensure_dependencies_reuses_valid_runtime(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    python = tmp_path / "runtime-python"
    python.write_text("", encoding="utf-8")
    executed: list[tuple[Path, Path]] = []
    saved: list[tuple[Path, dict[str, str | None]]] = []
    monkeypatch.setattr(deps, "_current_is_managed", lambda: False)
    monkeypatch.setattr(sys, "prefix", sys.base_prefix)
    monkeypatch.setattr(deps, "_ensure_windows_vlc", lambda: None)
    monkeypatch.setattr(deps, "_managed_python", lambda: python)
    monkeypatch.setattr(
        deps,
        "_versions_for_python",
        lambda target, dependencies=None: _satisfied_versions(),
    )
    monkeypatch.setattr(
        deps,
        "_exec_runtime",
        lambda target, script: executed.append((Path(target), script)) or True,
    )
    monkeypatch.setattr(
        deps,
        "save_runtime_manifest",
        lambda target, versions: saved.append((Path(target), versions)),
    )
    monkeypatch.setattr(deps, "_install_packages", lambda *args, **kwargs: pytest.fail("pip"))

    deps.ensure_dependencies(Path("main.py"))

    assert executed == [(python, Path("main.py"))]
    assert saved == [(python, _satisfied_versions())]


def test_system_complete_skips_invalid_runtime(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    python = tmp_path / "runtime-python"
    python.write_text("", encoding="utf-8")
    missing = deps.requirements()[0]
    managed_versions = _satisfied_versions()
    managed_versions[missing.package] = None
    executed: list[Path] = []
    monkeypatch.setattr(deps, "_current_is_managed", lambda: False)
    monkeypatch.setattr(sys, "prefix", sys.base_prefix)
    monkeypatch.setattr(deps, "_ensure_windows_vlc", lambda: None)
    monkeypatch.setattr(deps, "_managed_python", lambda: python)
    monkeypatch.setattr(
        deps,
        "_versions_for_python",
        lambda target, dependencies=None: dict(managed_versions),
    )
    monkeypatch.setattr(
        deps,
        "_versions_for_current",
        lambda dependencies=None: _satisfied_versions(),
    )
    monkeypatch.setattr(deps, "_install_packages", lambda *args, **kwargs: pytest.fail("pip"))
    monkeypatch.setattr(
        deps,
        "_exec_runtime",
        lambda target, script: executed.append(Path(target)) or True,
    )

    deps.ensure_dependencies(Path("main.py"))

    assert executed == []


def test_ensure_dependencies_installs_only_pending_in_runtime(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    python = tmp_path / "runtime-python"
    python.write_text("", encoding="utf-8")
    versions = _satisfied_versions()
    missing = deps.requirements()[0]
    versions[missing.package] = None
    installed: list[list[str]] = []
    executed: list[Path] = []

    def fake_versions(target: str | Path, dependencies=None) -> dict[str, str | None]:
        return dict(versions)

    def fake_install(
        target: str | Path,
        pending: list[deps.Dependency],
        extra: list[str] | None = None,
    ) -> bool:
        installed.append([dependency.package for dependency in pending])
        for dependency in pending:
            versions[dependency.package] = dependency.minimum
        return True

    monkeypatch.setattr(deps, "_current_is_managed", lambda: False)
    monkeypatch.setattr(sys, "prefix", sys.base_prefix)
    monkeypatch.setattr(deps, "_ensure_windows_vlc", lambda: None)
    monkeypatch.setattr(deps, "_managed_python", lambda: python)
    monkeypatch.setattr(deps, "_versions_for_python", fake_versions)
    monkeypatch.setattr(deps, "_versions_for_current", lambda dependencies=None: dict(versions))
    monkeypatch.setattr(deps, "_install_packages", fake_install)
    monkeypatch.setattr(
        deps,
        "_exec_runtime",
        lambda target, script: executed.append(Path(target)) or True,
    )
    monkeypatch.setattr(deps, "save_runtime_manifest", lambda *args: None)

    deps.ensure_dependencies(Path("main.py"))

    assert installed == [[missing.package]]
    assert executed == [python]


def test_runtime_manifest_roundtrip(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(deps, "_data_dir", lambda: tmp_path)
    python = tmp_path / "runtime" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text("", encoding="utf-8")
    versions = {"PySide6": "6.6.0"}

    deps.save_runtime_manifest(python, versions)

    data = deps.read_runtime_manifest()
    assert data["python"] == str(python)
    assert data["versions"] == versions
    assert data["requirements"]
    assert deps._runtime_python_from_manifest() == python


@pytest.mark.skipif(sys.platform != "linux", reason="ruta XDG solo en Linux")
def test_data_dir_uses_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert deps.venv_dir() == tmp_path / "PyAmp" / "runtime"


def test_requirements_file_exists_in_source_tree() -> None:
    assert deps.requirements_file() is not None
