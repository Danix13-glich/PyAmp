<p align="center">
  <img src="assets/logo.svg" alt="Logotipo de PyAmp" width="160">
</p>

<h1 align="center">PyAmp</h1>

<p align="center">
  Reproductor de música estilo Winamp para Linux, Windows y macOS.<br>
  Música local, radios online, espectro en tiempo real, letras y notificaciones de escritorio.
</p>

<p align="center">
  <a href="https://github.com/Danix13-glich/PyAmp/actions/workflows/ci.yml"><img src="https://github.com/Danix13-glich/PyAmp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey" alt="Plataformas">
</p>

<p align="center">
  <b>English version:</b> <a href="README_EN.md">README_EN.md</a>
</p>

## Funciones

- Reproducción local (MP3, FLAC, OGG, M4A, WAV...) con libVLC.
- Biblioteca en SQLite: escanear carpetas, buscar y vista de canciones.
- Favoritos con su propia vista.
- Radio online: emisoras encontradas según tu ubicación y las que añadas manualmente (nombre y URL).
- Descargas: busca en YouTube o pega un enlace, escucha antes de descargar y guarda en M4A o MP3 (con yt-dlp, software libre).
- Espectro FFT real en la cabecera (numpy + QPainter).
- Letras `.lrc` sincronizadas y editor de letras.
- Notificación nativa de escritorio en cada cambio de pista.
- 🔀 Aleatorio y 🔁 Repetir.
- Cuatro temas visuales (Sistema, Winamp oscuro, Verde terminal y Arena clara).
- Interfaz en español, inglés, italiano y árabe.
- Teclas multimedia e integración MPRIS en Linux.
- Multiplataforma: Linux (creado en Fedora KDE), Windows y macOS.

## Instalar y desinstalar el programa

También puedes descargar el paquete de cada plataforma desde la página de
[Releases](https://github.com/Danix13-glich/PyAmp/releases).

Si ejecutas desde el código y falta algún paquete de Python, la propia app los
instala la primera vez en un entorno local (`~/.local/share/PyAmp/runtime`) y
se reinicia sola; no hace falta crear el `.venv` ni ejecutar `pip`. En Linux
libVLC sigue siendo una librería del sistema (o usa el AppImage, que ya la
incluye). En Windows, si no hay VLC instalado, se descarga una copia portátil.

Puedes desinstalar PyAmp de dos formas:

- Desde la propia app: **Ajustes → General → Información → Desinstalar PyAmp**.
  PyAmp se cierra y elimina la instalación y todos sus datos ocultos.
- Desde la carpeta del proyecto: cierra PyAmp y ejecuta `python3 uninstall.py`.

Ambas opciones borran la aplicación instalada y **todos sus archivos ocultos**
(configuración, biblioteca, carátulas, letras, descargas guardadas por PyAmp,
caché, runtime e historial). Tu música no se toca: solo se eliminan los datos
que crea PyAmp. Si prefieres hacerlo a mano, estos son los comandos por
plataforma.

### Linux

**Instalar**

```bash
chmod +x pyamp_0.2.6.AppImage
mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/scalable/apps
install -m 755 pyamp_0.2.6.AppImage ~/.local/bin/pyamp.AppImage
install -m 644 assets/logo.svg ~/.local/share/icons/hicolor/scalable/apps/pyamp.svg 2>/dev/null || true
cat > ~/.local/share/applications/pyamp.desktop <<EOF
[Desktop Entry]
Type=Application
Name=PyAmp
Comment=Reproductor de música
Exec=$HOME/.local/bin/pyamp.AppImage
Icon=pyamp
Terminal=false
Categories=AudioVideo;Audio;Player;
StartupWMClass=PyAmp
EOF
update-desktop-database ~/.local/share/applications 2>/dev/null || true
```

**Desinstalar manualmente**

```bash
rm -f ~/.local/bin/pyamp.AppImage ~/.local/bin/pyamp
rm -f ~/.local/share/applications/pyamp.desktop
rm -f ~/.local/share/icons/hicolor/scalable/apps/pyamp.svg
rm -rf ~/.local/share/PyAmp ~/.config/PyAmp ~/.cache/PyAmp ~/.local/state/PyAmp
update-desktop-database ~/.local/share/applications 2>/dev/null || true
gtk-update-icon-cache -f -t ~/.local/share/icons/hicolor 2>/dev/null || true
```

### Windows 10/11

**Instalar** (PowerShell)

```powershell
$dest = "$env:LOCALAPPDATA\Programs\PyAmp"
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item .\pyamp_0.2.6.exe "$dest\pyamp.exe" -Force
$ws = New-Object -ComObject WScript.Shell
$shortcut = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\PyAmp.lnk"
$s = $ws.CreateShortcut($shortcut)
$s.TargetPath = "$dest\pyamp.exe"
$s.WorkingDirectory = $dest
$s.IconLocation = "$dest\pyamp.exe"
$s.Save()
```

**Desinstalar manualmente** (PowerShell)

```powershell
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\Programs\PyAmp" -ErrorAction SilentlyContinue
Remove-Item -Force "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\PyAmp.lnk" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\PyAmp" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$env:APPDATA\PyAmp" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$env:USERPROFILE\.pyamp" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "HKCU:\Software\PyAmp" -ErrorAction SilentlyContinue
```

### macOS 12+

**Instalar**

```bash
mkdir -p /tmp/pyamp-dmg
hdiutil attach pyamp_0.2.6.dmg -nobrowse -mountpoint /tmp/pyamp-dmg
mkdir -p "$HOME/Applications"
cp -R /tmp/pyamp-dmg/PyAmp.app "$HOME/Applications/"
hdiutil detach /tmp/pyamp-dmg
```

**Desinstalar manualmente**

```bash
rm -rf "$HOME/Applications/PyAmp.app"
defaults delete com.PyAmp.PyAmp 2>/dev/null || true
rm -f "$HOME/Library/Preferences/com.PyAmp.PyAmp.plist"
rm -rf "$HOME/Library/Application Support/PyAmp"
rm -rf "$HOME/Library/Caches/PyAmp"
rm -rf "$HOME/Library/Logs/PyAmp"
rm -rf "$HOME/Library/Saved Application State/com.PyAmp.PyAmp.savedState"
```

## Uso

- **Archivo → Abrir archivo(s) / Abrir carpeta** para reproducir.
- **Archivo → Escanear carpeta en biblioteca** para añadir música al catálogo.
- **Ver → Canciones / Favoritos / Radio online / Descargas** (`Ctrl+1`, `Ctrl+2`, `Ctrl+3`, `Ctrl+4`).
- **Ajustes** (`Ctrl+,`) para idioma, notificaciones, tema y atajos.

## Notificaciones

PyAmp muestra una notificación nativa cada vez que cambia la pista actual
(play, siguiente, anterior o salto en la playlist; nunca al pausar o
reanudar la misma pista). Se puede activar o desactivar y ajustar su
duración en **Ajustes → General**.

## Desarrollo

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest
ruff check src tests main.py
black --check src tests main.py
mypy
python main.py
```

## Contacto

Para más información o para informar de un error de uso, escribe a
**danieldiaz.dx3@gmail.com**.

## Licencia

MIT — ver [LICENSE](LICENSE). Copyright © 2026 Danix13-glich.
