from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.i18n import tr

WELCOME_MIN_SIZE = (720, 620)

_GUIDE_HTML = """
<h1>Bienvenido a PyAmp</h1>
<p>PyAmp es un reproductor de música para tu ordenador. No necesita cuenta,
no envía tu biblioteca a ningún sitio y no modifica tus archivos de audio.
Todo lo que importas, descargas o marcas se queda en tu equipo.</p>

<h2>Tu música</h2>
<ul>
  <li><b>Archivo → Abrir archivo(s)</b>: añade canciones sueltas.</li>
  <li><b>Archivo → Abrir carpeta</b>: añade una carpeta completa y recuerda
      su ubicación para las próximas veces.</li>
  <li><b>Archivo → Escanear biblioteca</b>: vuelve a buscar canciones nuevas
      en las carpetas guardadas.</li>
  <li>La biblioteca muestra título, artista, álbum, duración y carátula.
      Puedes ordenar, buscar, ocultar canciones y editar sus datos.</li>
  <li><b>Favoritos</b>: guarda las canciones que más te gustan.</li>
  <li><b>Playlists</b>: carga y guarda listas en formato de archivo para
      llevarlas a otro equipo.</li>
</ul>

<h2>Reproducción</h2>
<ul>
  <li>Reproduce, pausa, detén, avanza o retrocede con los botones o con
      los atajos de teclado.</li>
  <li>Activa <b>aleatorio</b> y <b>repetir</b> desde los controles.</li>
  <li>Cambia el volumen o silencia; el estado se conserva al cerrar.</li>
  <li>Si cierras a mitad de una canción, PyAmp recuerda por dónde ibas.</li>
  <li>Los botones multimedia del teclado o de los auriculares también
      funcionan.</li>
</ul>

<h2>Letras</h2>
<ul>
  <li><b>Ver → Ver letra</b> abre la letra de la canción actual.</li>
  <li>PyAmp busca primero un archivo <code>.lrc</code> junto a la música y,
      si no existe, puede buscarla en línea.</li>
  <li>El editor permite escribir o corregir la letra y añadir marcas de
      tiempo para sincronizarla con la canción.</li>
</ul>

<h2>Radio online</h2>
<ul>
  <li>Busca emisoras por nombre, país, idioma o estilo y escúchalas sin
      salir de PyAmp.</li>
  <li>Guarda tus emisoras favoritas y recupera la última que estabas
      escuchando.</li>
  <li>Puedes buscar canciones de una emisora y descargarlas si el contenido
      lo permite.</li>
</ul>

<h2>Descargas</h2>
<ul>
  <li>Descarga audio desde enlaces compatibles con yt-dlp y elige la calidad
      y la carpeta de destino.</li>
  <li>Las descargas aparecen en la vista <b>Descargas</b> con su progreso.</li>
  <li>Descarga solo contenido que tengas derecho a descargar y respeta las
      condiciones de cada servicio.</li>
</ul>

<h2>Historial, datos y copias</h2>
<ul>
  <li><b>Historial</b> muestra un ranking mensual de lo que más has escuchado.</li>
  <li>Puedes exportar e importar la configuración en un archivo <code>.json</code>
      para llevarla a otro equipo.</li>
  <li>La opción de ahorro de disco comprime carátulas y letras mientras no
      se usan, sin tocar la música original.</li>
  <li>Desde <b>Ajustes → Avanzado</b> puedes borrar datos de PyAmp sin borrar
      tus archivos de música.</li>
</ul>

<h2>Apariencia y ajustes</h2>
<ul>
  <li>Elige entre varios temas o crea el tuyo desde la vista de temas.</li>
  <li>Cambia el idioma, los atajos, las notificaciones y el escaneo
      automático en <b>Ajustes</b>.</li>
  <li>Puedes mostrar u ocultar la carátula, el espectro y las canciones
      ocultas desde el menú <b>Ver</b>.</li>
</ul>

<h2>Primeros pasos</h2>
<ol>
  <li>Abre una carpeta con tu música desde <b>Archivo → Abrir carpeta</b>.</li>
  <li>Espera a que termine el escaneo y pulsa una canción para reproducirla.</li>
  <li>Marca tus favoritas con la estrella y crea una playlist si quieres.</li>
  <li>Entra en <b>Ajustes</b> para elegir tema, idioma y atajos.</li>
</ol>

<p>La primera vez PyAmp prepara las librerías que necesita. Si ya están
instaladas, no vuelve a descargarlas. En los siguientes arranques reutiliza
ese entorno y empieza directamente.</p>

<p>Puedes volver a abrir esta guía desde <b>Ayuda → Guía de inicio</b>.</p>
"""


class WelcomeDialog(QDialog):
    """Guía que se muestra una sola vez, en el primer arranque."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Guía de inicio"))
        self.setModal(True)
        self.setMinimumSize(*WELCOME_MIN_SIZE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        title = QLabel(tr("Guía de inicio"))
        title_font = title.font()
        title_font.setBold(True)
        title_font.setPointSize(title_font.pointSize() + 2)
        title.setFont(title_font)
        layout.addWidget(title)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(_GUIDE_HTML)
        browser.setStyleSheet("QTextBrowser { border: none; background: transparent; }")
        browser.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        layout.addWidget(browser, stretch=1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setText(tr("Empezar a usar PyAmp"))
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
