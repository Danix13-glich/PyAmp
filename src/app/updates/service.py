"""Comprobación de actualizaciones contra los releases de GitHub."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

GITHUB_RELEASES_URL = "https://api.github.com/repos/Danix13-glich/PyAmp/releases"
GITHUB_REPO_URL = "https://github.com/Danix13-glich/PyAmp/releases"
USER_AGENT = "PyAmp-Updater"


def parse_version(text: str) -> tuple[int, ...] | None:
    match = re.search(r"(\d+(?:\.\d+)*)", str(text or ""))
    if match is None:
        return None
    try:
        return tuple(int(part) for part in match.group(1).split("."))
    except ValueError:
        return None


def is_newer(candidate: str, current: str) -> bool:
    new = parse_version(candidate)
    old = parse_version(current)
    if new is None or old is None:
        return False
    # Rellena con ceros para comparar (0.2.6 > 0.2.5; 0.10 > 0.9).
    width = max(len(new), len(old))
    new_padded = new + (0,) * (width - len(new))
    old_padded = old + (0,) * (width - len(old))
    return new_padded > old_padded


def pick_update(current: str, releases: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Mejor release estable más nuevo que ``current`` (o ``None``)."""
    best: dict[str, Any] | None = None
    best_version: tuple[int, ...] | None = None
    for release in releases:
        if not isinstance(release, dict):
            continue
        if release.get("draft") or release.get("prerelease"):
            continue
        tag = str(release.get("tag_name") or "").strip()
        version = parse_version(tag.lstrip("vV"))
        if version is None or not is_newer(tag, current):
            continue
        if best_version is None or version > best_version:
            best = release
            best_version = version
    return best


def choose_asset(release: dict[str, Any]) -> dict[str, Any] | None:
    assets = release.get("assets")
    if not isinstance(assets, (list, tuple)):
        return None
    suffix = ".AppImage"
    if sys.platform.startswith("win"):
        suffix = ".exe"
    elif sys.platform == "darwin":
        suffix = ".dmg"
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if name.lower().endswith(suffix) and url:
            return asset
    return None


def download_dir() -> Path:
    for name in ("DESCARGAS", "Downloads", "Descargas"):
        candidate = Path.home() / name
        if candidate.is_dir():
            return candidate
    return Path.home() / "Downloads"
