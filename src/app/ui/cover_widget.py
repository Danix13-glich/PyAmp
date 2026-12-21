from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

from app.i18n import tr

COVER_SIZE_PX = 64

_STYLE = "QLabel { border: none; padding: 0; background: transparent; }"

#: El logo se rasteriza una sola vez por tamaño; cambiarlo en cada pista
#: vacía costaba ~170 ms por repintado en el arranque.
_PLACEHOLDER_CACHE: dict[int, QPixmap] = {}


def station_initials(name: str) -> str:
    words = [word for word in str(name).split() if word]
    if not words:
        return "R"
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][:1] + words[1][:1]).upper()


def station_badge(name: str, size: int, accent: str, text_color: str) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(accent))
    painter.setPen(Qt.PenStyle.NoPen)
    radius = max(6, size // 8)
    painter.drawRoundedRect(QRect(0, 0, size, size), radius, radius)
    painter.setPen(QColor(text_color))
    font = QFont()
    font.setPixelSize(max(10, int(size * 0.42)))
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, station_initials(name))
    painter.end()
    return pixmap


def _assets_dir() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    return (Path(str(base)) if base else Path(__file__).resolve().parents[3]) / "assets"


def _to_grayscale(pixmap: QPixmap) -> QPixmap:
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y)
            gray = (299 * color.red() + 587 * color.green() + 114 * color.blue()) // 1000
            color.setRgb(gray, gray, gray, color.alpha())
            image.setPixelColor(x, y, color)
    return QPixmap.fromImage(image)


def placeholder_pixmap(size: int) -> QPixmap:
    size = int(size)
    cached = _PLACEHOLDER_CACHE.get(size)
    if cached is not None:
        return cached
    logo = QPixmap(str(_assets_dir() / "logo.svg"))
    if not logo.isNull():
        scaled = logo.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        pixmap = _to_grayscale(scaled)
    else:
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor("#9e9ea6"))
        font = QFont()
        font.setPixelSize(max(14, int(size * 0.58)))
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "♪")
        painter.end()
    _PLACEHOLDER_CACHE[size] = pixmap
    return pixmap


def save_station_placeholder(name: str, accent: str, text_color: str, path: Path) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        pixmap = station_badge(name, 512, accent, text_color)
        return pixmap.save(str(path))
    except Exception:  # noqa: BLE001 - un icono no debe tumbar la app
        return False


class CoverLabel(QLabel):

    double_clicked = Signal()

    def __init__(self, size: int = COVER_SIZE_PX, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._size = int(size)
        self.setFixedSize(self._size, self._size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setToolTip(tr("Carátula"))
        self.setStyleSheet(_STYLE)
        self.clear_cover()

    def clear_cover(self) -> None:
        self.setText("")
        self.setPixmap(placeholder_pixmap(self._size))

    def set_cover(self, path: str | Path | None) -> None:
        if not path:
            self.clear_cover()
            return
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            self.clear_cover()
            return
        scaled = pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setText("")
        self.setPixmap(scaled)

    def set_station_badge(self, name: str, accent: str, text_color: str) -> None:
        self.setText("")
        self.setToolTip(name)
        self.setPixmap(station_badge(name, self._size, accent, text_color))

    def mouseDoubleClickEvent(self, event: object) -> None:  # noqa: N802
        self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)  # type: ignore[arg-type]
