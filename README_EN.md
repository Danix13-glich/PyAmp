<p align="center">
  <img src="assets/logo.svg" alt="PyAmp logo" width="160">
</p>

<h1 align="center">PyAmp</h1>

<p align="center">
  A modern Winamp-style music player for Linux, Windows and macOS.<br>
  Local music, online radio, real-time spectrum, lyrics and desktop notifications.
</p>

<p align="center">
  <a href="https://github.com/Danix13-glich/PyAmp/actions/workflows/ci.yml"><img src="https://github.com/Danix13-glich/PyAmp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey" alt="Platforms">
</p>

<p align="center">
  <b>Español:</b> <a href="README.md">README.md</a>
</p>

## Features

- Local playback (MP3, FLAC, OGG, M4A, WAV...) through libVLC.
- SQLite library: scan folders, search and browse songs.
- Favorites with their own view.
- Online radio: stations found from your location and those you add manually (name and URL).
- Downloads: search YouTube or paste a link, preview before downloading and save as M4A or MP3 (powered by free, open-source yt-dlp).
- Real FFT spectrum in the header (numpy + QPainter).
- Synced `.lrc` lyrics and a lyrics editor.
- Native desktop notification on every track change.
- 🔀 Shuffle and 🔁 Repeat.
- Four visual themes (System, Winamp dark, Terminal green and Light sand).
- Spanish, English, Italian and Arabic interface.
- Media keys and MPRIS integration on Linux.
- Cross-platform: Linux (created on Fedora KDE), Windows and macOS.

## Install and uninstall

You can also download the package for each platform from the
[Releases](https://github.com/Danix13-glich/PyAmp/releases) page.

If you run from source and a Python package is missing, the app installs it on
first launch into a local environment (`~/.local/share/PyAmp/runtime`) and
restarts itself; you do not need to create the `.venv` or run `pip`. On Linux,
libVLC is still a system library (or use the AppImage, which bundles it). On
Windows, if VLC is not installed, a portable copy is downloaded.

To uninstall PyAmp, use either option:

- From the app itself: **Settings → General → Information → Uninstall PyAmp**.
  PyAmp closes and removes the installation and all its hidden data.
- From the project folder: close PyAmp and run `python3 uninstall.py`.

Both options delete the installed application and **all its hidden files**
(settings, library, covers, lyrics, downloads saved by PyAmp, cache, runtime
and history). Your music files are not touched: only the data created by PyAmp
is removed. If you prefer to do it manually, use the commands for each
platform below.

### Linux

**Install**

```bash
chmod +x pyamp_0.2.6.AppImage
mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/scalable/apps
install -m 755 pyamp_0.2.6.AppImage ~/.local/bin/pyamp.AppImage
install -m 644 assets/logo.svg ~/.local/share/icons/hicolor/scalable/apps/pyamp.svg 2>/dev/null || true
cat > ~/.local/share/applications/pyamp.desktop <<EOF
[Desktop Entry]
Type=Application
Name=PyAmp
Comment=Music player
Exec=$HOME/.local/bin/pyamp.AppImage
Icon=pyamp
Terminal=false
Categories=AudioVideo;Audio;Player;
StartupWMClass=PyAmp
EOF
update-desktop-database ~/.local/share/applications 2>/dev/null || true
```

**Uninstall manually**

```bash
rm -f ~/.local/bin/pyamp.AppImage ~/.local/bin/pyamp
rm -f ~/.local/share/applications/pyamp.desktop
rm -f ~/.local/share/icons/hicolor/scalable/apps/pyamp.svg
rm -rf ~/.local/share/PyAmp ~/.config/PyAmp ~/.cache/PyAmp ~/.local/state/PyAmp
update-desktop-database ~/.local/share/applications 2>/dev/null || true
gtk-update-icon-cache -f -t ~/.local/share/icons/hicolor 2>/dev/null || true
```

### Windows 10/11

**Install** (PowerShell)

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

**Uninstall manually** (PowerShell)

```powershell
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\Programs\PyAmp" -ErrorAction SilentlyContinue
Remove-Item -Force "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\PyAmp.lnk" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\PyAmp" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$env:APPDATA\PyAmp" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$env:USERPROFILE\.pyamp" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "HKCU:\Software\PyAmp" -ErrorAction SilentlyContinue
```

### macOS 12+

**Install**

```bash
mkdir -p /tmp/pyamp-dmg
hdiutil attach pyamp_0.2.6.dmg -nobrowse -mountpoint /tmp/pyamp-dmg
mkdir -p "$HOME/Applications"
cp -R /tmp/pyamp-dmg/PyAmp.app "$HOME/Applications/"
hdiutil detach /tmp/pyamp-dmg
```

**Uninstall manually**

```bash
rm -rf "$HOME/Applications/PyAmp.app"
defaults delete com.PyAmp.PyAmp 2>/dev/null || true
rm -f "$HOME/Library/Preferences/com.PyAmp.PyAmp.plist"
rm -rf "$HOME/Library/Application Support/PyAmp"
rm -rf "$HOME/Library/Caches/PyAmp"
rm -rf "$HOME/Library/Logs/PyAmp"
rm -rf "$HOME/Library/Saved Application State/com.PyAmp.PyAmp.savedState"
```

## Usage

- **File → Open file(s) / Open folder** to play.
- **File → Scan folder into library** to add music to the catalog.
- **View → Songs / Favorites / Online radio / Downloads** (`Ctrl+1`, `Ctrl+2`, `Ctrl+3`, `Ctrl+4`).
- **Settings** (`Ctrl+,`) for language, notifications, theme and shortcuts.

## Notifications

PyAmp shows a native notification every time the current track changes
(play, next, previous or a playlist jump; never when pausing or resuming
the same track). It can be enabled/disabled and its duration changed in
**Settings → General**.

## Development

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

## Contact

For more information or to report a usage issue, write to
**danieldiaz.dx3@gmail.com**.

## License

MIT — see [LICENSE](LICENSE). Copyright © 2026 Danix13-glich.
