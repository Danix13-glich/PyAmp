"""Hilos para consultar y descargar releases de GitHub."""

from __future__ import annotations

import contextlib
from typing import Any

from PySide6.QtCore import QThread, Signal

from app.updates.service import (
    GITHUB_RELEASES_URL,
    USER_AGENT,
    choose_asset,
    download_dir,
    pick_update,
)
from app.version import __version__


class ReleaseCheckWorker(QThread):

    update_found = Signal(dict)
    no_update = Signal(str)
    failed = Signal(str)

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)

    def run(self) -> None:
        try:
            import requests

            response = requests.get(
                GITHUB_RELEASES_URL,
                headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
        except Exception as exc:  # noqa: BLE001 - sin red, API caída...
            self.failed.emit(str(exc))
            return
        if not isinstance(data, list):
            self.failed.emit("Respuesta inesperada de GitHub")
            return
        releases = [item for item in data if isinstance(item, dict)]
        update = pick_update(__version__, releases)
        if update is None:
            self.no_update.emit(__version__)
            return
        self.update_found.emit(dict(update))


class ReleaseDownloadWorker(QThread):

    progress_changed = Signal(int)
    download_finished = Signal(str)
    failed = Signal(str)

    def __init__(self, release: dict[str, Any], parent: Any = None) -> None:
        super().__init__(parent)
        self._release = dict(release)

    def run(self) -> None:
        asset = choose_asset(self._release)
        if asset is None:
            self.failed.emit("Este release no incluye una versión para tu sistema")
            return
        url = str(asset.get("browser_download_url") or "")
        name = str(asset.get("name") or "pyamp-update.bin")
        target_dir = download_dir()
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.failed.emit(str(exc))
            return
        target = target_dir / name
        try:
            import requests

            with requests.get(
                url,
                headers={"User-Agent": USER_AGENT},
                stream=True,
                timeout=(10, 60),
            ) as response:
                response.raise_for_status()
                total = int(response.headers.get("Content-Length") or 0)
                done = 0
                with open(target, "wb") as handle:
                    for chunk in response.iter_content(chunk_size=1024 * 256):
                        if not chunk:
                            continue
                        handle.write(chunk)
                        done += len(chunk)
                        if total > 0:
                            self.progress_changed.emit(min(100, int(done * 100 / total)))
            self.progress_changed.emit(100)
        except Exception as exc:  # noqa: BLE001
            with contextlib.suppress(OSError):
                target.unlink(missing_ok=True)
            self.failed.emit(str(exc))
            return
        self.download_finished.emit(str(target.resolve()))
