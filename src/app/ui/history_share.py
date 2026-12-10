"""Compartir o guardar el ranking del historial como imagen con el tema activo.

La imagen se dibuja con los colores del tema seleccionado en Ajustes →
Apariencia, de modo que «Compartir» manda una foto con el look de la app.
El diálogo sirve para compartir (WhatsApp, Gmail, Telegram…) y para
descargar en PNG (y también en MD/TXT desde «Descargar»).
"""

from __future__ import annotations

import logging
import urllib.parse
from datetime import datetime
from pathlib import Path
from tempfile import gettempdir

from PySide6.QtCore import QRect, Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QGuiApplication,
    QImage,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from app.core.settings import get_settings
from app.i18n import tr
from app.themes.manager import Theme, get_theme

logger = logging.getLogger(__name__)

#: Color del recuadro según la posición (1.º, 2.º, 3.º y el resto).
MEDAL_COLORS = ("#d4af37", "#c0c0c0", "#cd7f32")
REST_COLOR = "#8a8a8a"

#: Tamaño de la imagen generada.
IMAGE_WIDTH = 760
HEADER_HEIGHT = 96
ROW_HEIGHT = 44
FOOTER_HEIGHT = 44
MARGIN = 24

#: Destinos de compartir (nombre visible → cómo se abre).
SHARE_TARGETS = ("WhatsApp", "Gmail", "Telegram")


# --------------------------------------------------------------- utilidades
def entry_title(entry: dict[str, object]) -> str:
    title = str(entry.get("title") or "").strip()
    if title:
        return title
    path = str(entry.get("path") or "")
    return Path(path).stem or tr("Sin título")


def entry_artist(entry: dict[str, object]) -> str:
    artist = str(entry.get("artist") or "").strip()
    return artist or tr("Artista desconocido")


def entry_int(entry: dict[str, object], key: str) -> int:
    value = entry.get(key)
    if isinstance(value, (int, float, str)):
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0
    return 0


def ranking_rows(entries: list[dict[str, object]] | None) -> list[dict[str, object]]:
    """Primeras 10 entradas del ranking, ya normalizadas."""
    rows: list[dict[str, object]] = []
    for entry in list(entries or [])[:10]:
        rows.append(
            {
                "title": entry_title(entry),
                "artist": entry_artist(entry),
                "count": entry_int(entry, "count"),
            }
        )
    return rows


def ranking_text(entries: list[dict[str, object]] | None, *, markdown: bool = False) -> str:
    """Ranking en texto plano (TXT) o Markdown (MD)."""
    heading = tr("Las 10 canciones más escuchadas")
    lines: list[str] = []
    lines.append(f"# PyAmp — {heading}" if markdown else f"PyAmp — {heading}")
    lines.append("")
    rows = ranking_rows(entries)
    if not rows:
        lines.append(tr("Todavía no hay canciones escuchadas."))
    for index, row in enumerate(rows):
        title = entry_title(row)
        artist = entry_artist(row)
        count = entry_int(row, "count")
        if markdown:
            lines.append(f"{index + 1}. **{title}** — {artist} ({count}×)")
        else:
            lines.append(f"{index + 1}. {title} — {artist} ({count}×)")
    lines.append("")
    lines.append(tr("Compartido desde PyAmp"))
    return "\n".join(lines)


def render_ranking_image(
    entries: list[dict[str, object]] | None, theme: Theme | None = None
) -> QImage:
    """Dibuja el ranking con los colores del tema activo."""
    theme = theme or get_theme(get_settings().theme_id)
    rows = ranking_rows(entries)
    width = IMAGE_WIDTH
    height = HEADER_HEIGHT + len(rows) * ROW_HEIGHT + FOOTER_HEIGHT

    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(theme.color("window_bg")))

    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Cabecera: título + fecha.
        title_font = QFont()
        title_font.setPixelSize(26)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(QColor(theme.color("header_title")))
        painter.drawText(
            QRect(MARGIN, 20, width - 2 * MARGIN, 36),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            tr("Las 10 canciones más escuchadas"),
        )

        sub_font = QFont()
        sub_font.setPixelSize(15)
        painter.setFont(sub_font)
        painter.setPen(QColor(theme.color("text_muted")))
        painter.drawText(
            QRect(MARGIN, 56, width - 2 * MARGIN, 24),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            datetime.now().strftime("%d/%m/%Y"),
        )
        painter.setPen(QColor(theme.color("border")))
        painter.drawLine(MARGIN, HEADER_HEIGHT - 12, width - MARGIN, HEADER_HEIGHT - 12)

        # Filas del ranking.
        row_font = QFont()
        row_font.setPixelSize(17)
        painter.setFont(row_font)
        metrics = painter.fontMetrics()
        for index, row in enumerate(rows):
            top = HEADER_HEIGHT + index * ROW_HEIGHT
            color = MEDAL_COLORS[index] if index < len(MEDAL_COLORS) else REST_COLOR
            text_color = "#101014" if index < len(MEDAL_COLORS) else "#ffffff"
            box = QRect(MARGIN, top + 4, width - 2 * MARGIN, ROW_HEIGHT - 10)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(box, 8, 8)
            painter.setPen(QColor(text_color))
            text = tr("{rank}. {title} — {artist}  ({count}×)").format(
                rank=index + 1,
                title=row["title"],
                artist=row["artist"],
                count=row["count"],
            )
            painter.drawText(
                box.adjusted(14, 0, -14, 0),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                metrics.elidedText(
                    text,
                    Qt.TextElideMode.ElideRight,
                    box.width() - 28,
                ),
            )

        # Pie con la marca.
        foot_font = QFont()
        foot_font.setPixelSize(14)
        painter.setFont(foot_font)
        painter.setPen(QColor(theme.color("text_muted")))
        painter.drawText(
            QRect(MARGIN, height - FOOTER_HEIGHT, width - 2 * MARGIN, FOOTER_HEIGHT - 8),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            "PyAmp",
        )
    finally:
        painter.end()
    return image


def image_to_bytes(image: QImage) -> bytes:
    """PNG en memoria (para el portapapeles o para guardarlo)."""
    from PySide6.QtCore import QBuffer, QIODevice

    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    data = bytes(buffer.data())
    buffer.close()
    return data


def build_share_url(target: str, text: str) -> str:
    """URL de compartir de cada servicio (la imagen va en el portapapeles)."""
    payload = text.strip()
    if len(payload) > 1200:
        payload = payload[:1200] + "…"
    quoted = urllib.parse.quote(payload)
    if target == "WhatsApp":
        return f"https://wa.me/?text={quoted}"
    if target == "Gmail":
        subject = urllib.parse.quote(tr("Las 10 canciones más escuchadas"))
        return f"https://mail.google.com/mail/?view=cm&fs=1&su={subject}&body={quoted}"
    if target == "Telegram":
        return f"https://t.me/share/url?url=&text={quoted}"
    return ""


class HistoryShareDialog(QDialog):
    """Compartir la imagen del ranking (y guardarla en PNG/MD/TXT)."""

    def __init__(
        self,
        entries: list[dict[str, object]] | None = None,
        *,
        allow_text: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._entries = list(entries or [])[:10]
        self._allow_text = bool(allow_text)
        self.setWindowTitle(
            tr("Descargar historial") if self._allow_text else tr("Compartir historial")
        )
        self.setModal(True)
        self.setMinimumWidth(560)

        theme = get_theme(get_settings().theme_id)
        self._image = render_ranking_image(self._entries, theme)
        self._text = ranking_text(self._entries)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        preview = QLabel()
        pixmap = QPixmap.fromImage(self._image)
        preview.setPixmap(
            pixmap.scaled(
                520,
                260,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(preview)

        layout.addWidget(QLabel(tr("Compartir en:")))

        targets = QHBoxLayout()
        targets.setSpacing(8)
        for name in SHARE_TARGETS:
            button = QPushButton(name)
            button.clicked.connect(lambda _checked=False, who=name: self._share(who))
            targets.addWidget(button)
        copy_button = QPushButton(tr("Copiar imagen"))
        copy_button.clicked.connect(lambda: self._copy_only())
        targets.addWidget(copy_button)
        open_button = QPushButton(tr("Abrir con…"))
        open_button.setToolTip(tr("Abre la imagen con la aplicación del sistema"))
        open_button.clicked.connect(self._open_with_system)
        targets.addWidget(open_button)
        targets.addStretch(1)
        layout.addLayout(targets)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._status.setStyleSheet(f"color: {theme.color('text_muted')};")
        layout.addWidget(self._status)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self._combo_format = QComboBox()
        self._combo_format.addItem(tr("Imagen PNG (*.png)"), "png")
        if self._allow_text:
            self._combo_format.addItem(tr("Texto Markdown (*.md)"), "md")
            self._combo_format.addItem(tr("Texto plano (*.txt)"), "txt")
        else:
            self._combo_format.hide()
        actions.addWidget(self._combo_format)

        download = QPushButton(tr("Descargar"))
        download.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton))
        download.clicked.connect(self._download)
        actions.addWidget(download)
        actions.addStretch(1)

        close = QPushButton(tr("Cerrar"))
        close.clicked.connect(self.accept)
        actions.addWidget(close)
        layout.addLayout(actions)

    # ------------------------------------------------------------- acciones
    def _copy_only(self) -> None:
        QGuiApplication.clipboard().setImage(self._image)
        self._status.setText(tr("Imagen copiada al portapapeles"))

    def _share(self, target: str) -> None:
        # La imagen siempre al portapapeles: los servicios web no admiten
        # adjuntos por URL, así que se pega tras abrir la conversación.
        QGuiApplication.clipboard().setImage(self._image)
        url = build_share_url(target, self._text)
        if url:
            QDesktopServices.openUrl(QUrl(url))
        self._status.setText(
            tr("Imagen copiada al portapapeles; pégala en {target}").format(target=target)
        )

    def _open_with_system(self) -> None:
        path = Path(gettempdir()) / "pyamp-historial.png"
        try:
            path.write_bytes(image_to_bytes(self._image))
        except OSError as exc:
            logger.warning("No se pudo guardar la imagen para abrir: %s", exc)
            self._status.setText(tr("No se pudo guardar la imagen: {error}").format(error=exc))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        self._status.setText(tr("Imagen abierta con la aplicación del sistema"))

    def _download(self) -> None:
        fmt = str(self._combo_format.currentData() or "png")
        filters = {
            "png": tr("Imagen PNG (*.png)"),
            "md": tr("Texto Markdown (*.md)"),
            "txt": tr("Texto plano (*.txt)"),
        }
        default = f"pyamp-historial-{datetime.now():%Y-%m-%d}.{fmt}"
        path, _chosen = QFileDialog.getSaveFileName(
            self, tr("Descargar historial"), default, filters.get(fmt, filters["png"])
        )
        if not path:
            return
        target = Path(path)
        try:
            if fmt == "png":
                if not self._image.save(str(target), "PNG"):
                    raise OSError("QImage.save devolvió False")
            else:
                target.write_text(self._text, encoding="utf-8")
        except OSError as exc:
            logger.warning("No se pudo guardar el historial: %s", exc)
            self._status.setText(tr("No se pudo guardar: {error}").format(error=exc))
            return
        self._status.setText(tr("Guardado en {path}").format(path=str(target)))
