from __future__ import annotations

import json
from pathlib import Path

from app.core.dx1 import DX1_FORMAT, DX1_VERSION, export_dx1, import_dx1, parse_dx1
from app.core.settings import Settings


def test_export_dx1_writes_plain_json_and_import_restores_settings(tmp_path: Path) -> None:
    source = Settings(tmp_path / "source.conf")
    source.volume = 33
    source.language = "en"
    source.auto_scan_on_start = True

    target = export_dx1(tmp_path / "copia", source)
    assert target == tmp_path / "copia.json"
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["formato"] == DX1_FORMAT
    assert payload["version"] == DX1_VERSION
    assert "Interfaz" in payload["secciones"]
    assert "Sistema" in payload["secciones"]

    restored = Settings(tmp_path / "restored.conf")
    summary = import_dx1(target, restored)

    assert restored.volume == 33
    assert restored.language == "en"
    assert restored.auto_scan_on_start is True
    assert summary["settings"] > 0
    assert summary["sections"] == ["Biblioteca", "Historial", "Interfaz", "Radio", "Sistema"]


def test_parse_dx1_still_reads_legacy_markdown_blocks() -> None:
    legacy = """# PyAmp\n\n| campo | valor |\n| --- | --- |\n| version | 1 |\n\n## Interfaz\n\n```json\n{\"tema\": \"verde-terminal\"}\n```\n"""

    parsed = parse_dx1(legacy)

    assert parsed["meta"]["version"] == "1"
    assert parsed["sections"]["Interfaz"] == {"tema": "verde-terminal"}
