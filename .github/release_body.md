# PyAmp 0.2.6

## Correcciones importantes

- **Letras, radio y búsqueda de canciones vuelven a funcionar en los paquetes**: el AppImage, el .exe y el .dmg no encontraban los certificados HTTPS del sistema, así que toda conexión segura fallaba. Ahora PyAmp incluye los certificados públicos de **certifi** (software libre) y las búsquedas online funcionan.
- **Búsqueda en YouTube con el yt-dlp incluido**: buscar la canción que suena en la radio ya no necesita instalar yt-dlp aparte; se usa el que va dentro de la app.
- **Descargar la canción de la radio**: usa el mismo motor yt-dlp incluido, guarda en M4A sin recodificar y añade carátula y metadatos.

## Descargas

- **Nueva vista Descargas** (`Ctrl+4`): pega un enlace de YouTube o escribe un título, escucha una vista previa y elige carpeta, nombre y formato.
- **M4A o MP3**: M4A no recodifica; MP3 necesita FFmpeg instalado en el sistema.
- Las canciones descargadas se añaden solas a la biblioteca y al historial.

## Desinstalación

- **Desde la app**: Ajustes → General → Información → Desinstalar PyAmp.
- **Desde la carpeta del proyecto**: cierra PyAmp y ejecuta `python3 uninstall.py`.
- Elimina la instalación y los datos ocultos de PyAmp (configuración, biblioteca, carátulas, letras, caché e historial) sin tocar tu música.

## Otras mejoras

- **Cuatro temas visuales**, incluido el nuevo tema **Sistema** que sigue el aspecto del escritorio.
- Descargas, letras y radio completadas, con mejoras en carátulas, notificaciones y búsqueda de emisoras.

Todo funciona con servicios y librerías de **código abierto y gratuitos**: LRCLIB (letras), radio-browser (emisoras), yt-dlp (búsqueda y descargas) y certifi (certificados).

## Archivos

- `pyamp_0.2.6.AppImage` — Linux (x86_64)
- `pyamp_0.2.6.exe` — Windows (x64)
- `pyamp_0.2.6.dmg` — macOS (Intel, funciona también en Apple Silicon con Rosetta)

> En Linux el AppImage incluye libVLC. En Windows y macOS las versiones empaquetadas también lo incluyen; si el audio no arranca, instala VLC desde videolan.org.
