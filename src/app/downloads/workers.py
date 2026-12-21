"""Hilos de trabajo para búsqueda, preescucha y descarga de canciones."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QThread, Signal

from . import service


class SearchWorker(QThread):

    results_ready = Signal(list)
    failed = Signal(str)

    def __init__(self, query: str, parent: Any = None) -> None:
        super().__init__(parent)
        self._query = str(query)

    def run(self) -> None:
        error = service.ensure_available()
        if error is not None:
            self.failed.emit(error)
            return
        try:
            results = service.search(self._query)
        except Exception as exc:  # noqa: BLE001 - red, yt-dlp, etc.
            self.failed.emit(str(exc))
            return
        self.results_ready.emit(results)


class PreviewWorker(QThread):

    preview_ready = Signal(str, str, str)  # url, título, artista
    failed = Signal(str)

    def __init__(self, url: str, title: str = "", artist: str = "", parent: Any = None) -> None:
        super().__init__(parent)
        self._url = str(url)
        self._title = str(title)
        self._artist = str(artist)

    def run(self) -> None:
        error = service.ensure_available()
        if error is not None:
            self.failed.emit(error)
            return
        try:
            direct, resolved_title, resolved_artist = service.resolve_audio_url(self._url)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return
        self.preview_ready.emit(
            direct,
            self._title or resolved_title,
            self._artist or resolved_artist,
        )


class DownloadWorker(QThread):

    progress_changed = Signal(int)
    download_finished = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        url: str,
        folder: str,
        fmt: str = "m4a",
        filename: str = "",
        parent: Any = None,
    ) -> None:
        super().__init__(parent)
        self._url = str(url)
        self._folder = str(folder)
        self._fmt = str(fmt)
        self._filename = str(filename)

    def run(self) -> None:
        error = service.ensure_available()
        if error is not None:
            self.failed.emit(error)
            return
        try:
            path = service.download(
                self._url,
                self._folder,
                self._fmt,
                progress_cb=self.progress_changed.emit,
                filename=self._filename,
            )
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return
        self.download_finished.emit(path)
