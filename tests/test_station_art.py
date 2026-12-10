from __future__ import annotations

from pathlib import Path

import pytest

from app.radio import station_art


def test_icons_dir_usa_el_proyecto_en_desarrollo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "PyAmp"
    module = root / "src" / "app" / "radio" / "station_art.py"
    module.parent.mkdir(parents=True)
    module.write_text("", encoding="utf-8")
    (root / "pyamp.spec").write_text("", encoding="utf-8")
    monkeypatch.setattr(station_art, "__file__", str(module))

    assert station_art.station_icons_dir() == root / "src" / "resources" / "icons"


def test_icons_dir_cae_en_los_datos_si_no_hay_proyecto(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = tmp_path / "paquete" / "station_art.py"
    module.parent.mkdir(parents=True)
    module.write_text("", encoding="utf-8")
    monkeypatch.setattr(station_art, "__file__", str(module))
    monkeypatch.setattr(station_art, "DATA_DIR", tmp_path / "datos")

    assert station_art.station_icons_dir() == tmp_path / "datos" / "icons"
