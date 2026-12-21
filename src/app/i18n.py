from __future__ import annotations

#: Idioma por defecto (y fuente de los textos del programa).
DEFAULT_LANGUAGE = "es"

#: Idiomas disponibles: código → nombre para mostrar (en su propio idioma).
LANGUAGES: dict[str, str] = {
    "es": "Español",
    "en": "English",
    "it": "Italiano",
    "ar": "العربية",
}

#: Idiomas que se escriben de derecha a izquierda.
RTL_LANGUAGES = frozenset({"ar"})

#: Idioma activo en este proceso (lo cambia :func:`set_language`).
_LANGUAGE = DEFAULT_LANGUAGE

#: Traducciones al inglés, con la cadena española como clave.
#: Los textos con ``{...}`` son plantillas: el llamante las formatea.
_EN: dict[str, str] = {
    # ------------------------------------------------------- ventana: menús
    "&Archivo": "&File",
    "Abrir &archivo(s)...": "Open &file(s)...",
    "Abrir &carpeta...": "Open &folder...",
    "Escanear &biblioteca": "Scan &library",
    "Escanear &otra carpeta...": "Scan &another folder...",
    "Buscar canciones...": "Find songs...",
    "Creación": "Created",
    "Añadida el {date}": "Added on {date}",
    "&Cargar playlist...": "&Load playlist...",
    "&Guardar playlist como...": "&Save playlist as...",
    "&Salir": "&Quit",
    "&Ver": "&View",
    "Canciones (&tabla)": "Songs (&table)",
    "F&avoritos (★)": "F&avorites (★)",
    "&Radio online": "&Online radio",
    "Mostrar es&trograma": "Show s&pectrum",
    "Mostrar &imagen": "Show &image",
    "Ventana grande": "Maximized window",
    "Ver &letra": "View &lyrics",
    "Ver letra": "View lyrics",
    "&Tema": "&Theme",
    "&Editar": "&Edit",
    "&Editar letra...": "&Edit lyrics...",
    "Editar o escribir la letra de la canción seleccionada": (
        "Edit or write the lyrics of the selected song"
    ),
    "&Ajustes...": "&Settings...",
    # -------------------------------------------------- ventana: transporte
    "Anterior": "Previous",
    "Siguiente": "Next",
    "Pista anterior": "Previous track",
    "Pista siguiente": "Next track",
    "Reproducir/pausar": "Play/pause",
    "Pausar": "Pause",
    "Reanudar": "Resume",
    "Reproducir": "Play",
    "Aleatorio": "Shuffle",
    "Aleatorio: siguiente pista al azar": "Shuffle: play the next track at random",
    "Repetir": "Repeat",
    "Repetir: repite la pista actual una vez y se desactiva": (
        "Repeat: play the current track once more, then turn off"
    ),
    "Velocidad de reproducción": "Playback speed",
    "Velocidad de reproducción: {speed}": "Playback speed: {speed}",
    "Velocidad {speed}": "Speed {speed}",
    "Repetición desactivada (repetida una vez)": "Repeat off (played once more)",
    "Marcar la pista actual como favorita": "Mark the current track as a favorite",
    "Favorito": "Favorite",
    "Silenciar": "Mute",
    "Silenciar (mute)": "Mute",
    "Volumen": "Volume",
    "Posición": "Position",
    "Posición de reproducción": "Playback position",
    "Pista anterior (multimedia)": "Previous track (media)",
    "Reproducir/pausar (multimedia)": "Play/pause (media)",
    "Reproducir (multimedia)": "Play (media)",
    "Pausar (multimedia)": "Pause (media)",
    "Pista siguiente (multimedia)": "Next track (media)",
    # ---------------------------------------------------- ventana: estados
    "Audio no disponible": "Audio unavailable",
    "Escaneando {folder} ...": "Scanning {folder} ...",
    "No se encontraron archivos de audio": "No audio files found",
    "{count} pistas añadidas": "{count} tracks added",
    "Ya hay un escaneo en curso": "A scan is already running",
    "Sin carpetas guardadas — «Archivo → Escanear biblioteca»": (
        "No saved folders — “File → Scan library”"
    ),
    "Escaneando… {processed} archivos ({current})": "Scanning… {processed} files ({current})",
    "Biblioteca: {added} añadidas, {updated} actualizadas, {skipped} sin cambios, "
    "{removed} eliminadas": (
        "Library: {added} added, {updated} updated, {skipped} unchanged, {removed} removed"
    ),
    ", {errors} errores": ", {errors} errors",
    " (escaneo cancelado)": " (scan cancelled)",
    "▶ {name} ({count} pistas en cola)": "▶ {name} ({count} tracks queued)",
    "{count} pistas en cola — ▶ para reproducir": "{count} tracks queued — ▶ to play",
    "Playlist cargada ({count} pistas en cola)": "Playlist loaded ({count} tracks queued)",
    "La playlist está vacía": "The playlist is empty",
    "Playlist guardada en {path}": "Playlist saved to {path}",
    "Playlist vaciada": "Playlist cleared",
    "Atajos de teclado actualizados": "Keyboard shortcuts updated",
    "Notificaciones activadas": "Notifications enabled",
    "Notificaciones desactivadas": "Notifications disabled",
    "Notificación de prueba": "Test notification",
    "PyAmp funciona correctamente": "PyAmp is working correctly",
    "La notificación falló: {error}": "The notification failed: {error}",
    "Notificación de prueba enviada": "Test notification sent",
    "PyAmp se ha restablecido": "PyAmp has been reset",
    "Abre de nuevo PyAmp para continuar.": "Open PyAmp again to continue.",
    "PyAmp restablecido. Abre de nuevo la app.": "PyAmp reset. Open the app again.",
    "No se pudo completar el restablecimiento: {error}": (
        "The reset could not be completed: {error}"
    ),
    "Favorito no guardado: {error}": "Favorite not saved: {error}",
    "★ Añadida a favoritos": "★ Added to favorites",
    "★ Quitada de favoritos": "★ Removed from favorites",
    "Espectrograma visible": "Spectrum shown",
    "Espectrograma oculto": "Spectrum hidden",
    "Imagen visible": "Image shown",
    "Imagen oculta": "Image hidden",
    "Aleatorio activado": "Shuffle on",
    "Aleatorio desactivado": "Shuffle off",
    "Repetición activada": "Repeat on",
    "Repetición desactivada": "Repeat off",
    "Selecciona una canción para editar su letra (o reproduce una)": (
        "Select a song to edit its lyrics (or play one)"
    ),
    "Letra guardada en {path}": "Lyrics saved to {path}",
    "▶ Saltado a {time} (letra)": "▶ Jumped to {time} (lyrics)",
    # ------------------------------------------------- diálogos de fichero
    "Abrir archivos de audio": "Open audio files",
    "Archivos de audio ({filters});;Todos los archivos (*)": (
        "Audio files ({filters});;All files (*)"
    ),
    "Abrir carpeta": "Open folder",
    "Escanear carpeta para la biblioteca": "Scan folder for the library",
    "Cargar playlist": "Load playlist",
    "Playlists (*.m3u *.m3u8);;Todos los archivos (*)": ("Playlists (*.m3u *.m3u8);;All files (*)"),
    "Guardar playlist como": "Save playlist as",
    "Playlist M3U (*.m3u);;Todos los archivos (*)": "M3U playlist (*.m3u);;All files (*)",
    "No se pudo cargar la playlist: {error}": "Could not load the playlist: {error}",
    "No se pudo guardar la playlist: {error}": "Could not save the playlist: {error}",
    "Exportar favoritos": "Export favorites",
    "Importar favoritos": "Import favorites",
    "Exportar la lista de favoritos a un archivo M3U": ("Export the favorites list to an M3U file"),
    "Marcar como favoritas las canciones de un archivo M3U": (
        "Mark the songs in an M3U file as favorites"
    ),
    "Exportar lista de favoritos": "Export favorites list",
    "Importar lista de favoritos": "Import favorites list",
    "No se pudo exportar la lista de favoritos: {error}": (
        "Could not export the favorites list: {error}"
    ),
    "No hay canciones favoritas para exportar.": "There are no favorite songs to export.",
    "Favoritos exportados en {path} ({count} canciones).": (
        "Favorites exported to {path} ({count} songs)."
    ),
    "Favoritos exportados en {path} (1 canción).": ("Favorites exported to {path} (1 song)."),
    "No se pudo importar la lista de favoritos: {error}": (
        "Could not import the favorites list: {error}"
    ),
    "Se marcaron {count} canciones como favoritas.": ("{count} songs were marked as favorites."),
    "Se marcó 1 canción como favorita.": "1 song was marked as a favorite.",
    "La lista no contiene canciones.": "The list contains no songs.",
    "… y {count} más": "… and {count} more",
    "Ninguna canción de la lista está en tu biblioteca.": (
        "None of the songs in the list are in your library."
    ),
    "Estas canciones de la lista no están en tu biblioteca:\n\n{missing}": (
        "These songs from the list are not in your library:\n\n{missing}"
    ),
    # ------------------------------------------------------ vista Canciones
    "Nombre": "Name",
    "Duración": "Duration",
    "Artista": "Artist",
    "Buscar nombre, artista o álbum...": "Search name, artist or album...",
    "Refrescar canciones": "Refresh songs",
    "Catálogo cargado": "Catalog loaded",
    "Sin resultados para «{term}»": "No results for “{term}”",
    "Aún no hay favoritas — marca ★ en la vista Canciones": (
        "No favorites yet — mark ★ in the Songs view"
    ),
    "Biblioteca vacía — «Archivo → Escanear biblioteca»": ("Library empty — “File → Scan library”"),
    "{visible} de {total} canciones · {favorites} favoritas": (
        "{visible} of {total} songs · {favorites} favorites"
    ),
    # ------------------------------------------------------ panel Biblioteca
    "Buscar título, artista o álbum...": "Search title, artist or album...",
    "Refrescar biblioteca": "Refresh library",
    "Biblioteca": "Library",
    "Totales de la biblioteca": "Library totals",
    "(Sin artista)": "(No artist)",
    "(Sin álbum)": "(No album)",
    "(mostrando solo los primeros {limit} resultados)": (
        "(showing only the first {limit} results)"
    ),
    "{count} pistas": "{count} tracks",
    "{tracks} pistas · {artists} artistas · {albums} álbumes": (
        "{tracks} tracks · {artists} artists · {albums} albums"
    ),
    # -------------------------------------------------------------- Ajustes
    "Ajustes de PyAmp": "PyAmp Settings",
    "General": "General",
    "Idioma:": "Language:",
    "Idioma de la aplicación. Al aceptar, PyAmp se reinicia en el idioma elegido.": (
        "Application language. On accept, PyAmp restarts in the chosen language."
    ),
    "Notificaciones": "Notifications",
    "Apariencia": "Appearance",
    "Atajos": "Shortcuts",
    "Información": "About",
    "Activar notificaciones de escritorio": "Enable desktop notifications",
    "Probar notificación": "Test notification",
    "Envía una notificación de prueba ahora": "Send a test notification now",
    "Tema:": "Theme:",
    "Tema visual de toda la aplicación": "Visual theme for the whole application",
    "Mostrar espectrograma en la cabecera": "Show spectrum in the header",
    "Mostrar imagen en la cabecera": "Show image in the header",
    "Pulsa la combinación nueva en cada recuadro. Vacío = valor por defecto.": (
        "Press the new combination in each box. Empty = default value."
    ),
    "Ver: Canciones": "View: Songs",
    "Ver: Favoritos": "View: Favorites",
    "Ver: Radio": "View: Radio",
    "Abrir archivo(s)": "Open file(s)",
    "Guardar playlist": "Save playlist",
    "Ajustes": "Settings",
    "Salir": "Quit",
    "Versión:": "Version:",
    "Notificador:": "Notifier:",
    "Biblioteca:": "Library:",
    "Idioma": "Language",
    # ---------------------------------------------------------------- radio
    "Radio online": "Online radio",
    "Radio": "Radio",
    "Emisora": "Station",
    "Género": "Genre",
    "País": "Country",
    "Detener": "Stop",
    "Añadir": "Add",
    "Editar": "Edit",
    "Eliminar": "Remove",
    "Buscar emisora, género o país...": "Search station, genre or country...",
    "{shown} de {total} emisoras": "{shown} of {total} stations",
    "Selecciona una emisora": "Select a station",
    "No hay emisoras: busca o añade una": "No stations: search or add one",
    "Esa emisora ya está en la lista.": "That station is already in the list.",
    "Solo se pueden editar tus emisoras": "Only your stations can be edited",
    "Solo se pueden borrar tus emisoras": "Only your stations can be deleted",
    "¿Eliminar «{name}»?": "Delete “{name}”?",
    "Reproduciendo {name}": "Playing {name}",
    "▶ {name} (radio)": "▶ {name} (radio)",
    "Radio detenida": "Radio stopped",
    "Emisora de radio": "Radio station",
    "Nombre:": "Name:",
    "Dirección (URL):": "Address (URL):",
    "Género:": "Genre:",
    "Clásica": "Classical",
    "Actualidad": "News",
    "Cultura": "Culture",
    "EE. UU.": "USA",
    "Suiza": "Switzerland",
    "Francia": "France",
    "España": "Spain",
    "Buscar emisoras": "Search stations",
    "Busca emisoras online de tu zona": "Search online stations near you",
    "Aún no tienes emisoras. Busca las de tu zona.": (
        "You have no stations yet. Search for ones near you."
    ),
    "Buscando emisoras…": "Searching stations…",
    "Usando tu ubicación para buscarlas…": "Using your location to find them…",
    "Se encontraron {n} emisoras": "Found {n} stations",
    "No se pudieron buscar emisoras: {error}": "Could not search stations: {error}",
    # ----------------------------------------------------------------- letra
    "Letra — PyAmp": "Lyrics — PyAmp",
    "Letra no disponible :(": "Lyrics not available :(",
    "No se encontró letra sincronizada en internet": "No synchronized lyrics found online",
    "No se pudo conectar con el buscador de letras. Inténtalo de nuevo.": "Could not connect to the lyrics search. Try again.",
    "No hay ninguna pista en reproducción": "No track is playing",
    "No encontré «{stem}.lrc» (junto al audio o en {directory})": (
        "I couldn't find “{stem}.lrc” (next to the audio or in {directory})"
    ),
    "No se pudo leer {name}: {error}": "Could not read {name}: {error}",
    "{name}: sin marcas de tiempo [mm:ss]": "{name}: no timestamps [mm:ss]",
    "Letra: {name}": "Lyrics: {name}",
    # -------------------------------------------------------- editor de letras
    "Editar letra — {title}": "Edit lyrics — {title}",
    "Existente": "Existing",
    "Nuevo": "New",
    "Formato: una línea por frase. Para sincronizar añade marcas de tiempo "
    "«[mm:ss]» al principio de cada línea.": (
        "Format: one line per phrase. To sync, add timestamps “[mm:ss]” "
        "at the start of each line."
    ),
    "Escribe aquí la letra de la canción...": "Write the song lyrics here...",
    "Guardar": "Save",
    "No se pudo guardar": "Could not save",
    "No se pudo escribir {path}:\n{error}": "Could not write {path}:\n{error}",
    # --------------------------------------------------- carátula / metadatos
    "Carátula": "Cover",
    "Artista desconocido": "Unknown artist",
    "Sin título": "Untitled",
    # --------------------------------------------------- 0.2.0: ventana/temas
    "Tamaño de la ventana:": "Window size:",
    "Ancho": "Width",
    "Alto": "Height",
    "Tamaño por defecto de la ventana principal": "Default main window size",
    "Tamaño de ventana: {width}×{height}": "Window size: {width}×{height}",
    "Crear tema nuevo…": "Create new theme…",
    "Crear tema nuevo": "Create new theme",
    "Nombre del tema:": "Theme name:",
    "Mi tema": "My theme",
    "Nombre para el nuevo tema": "Name for the new theme",
    "Fondo:": "Background:",
    "Texto:": "Text:",
    "Acento:": "Accent:",
    "Elegir color": "Choose color",
    "Mostrar archivos ocultos": "Show hidden files",
    "Los archivos ocultos aparecen al principio, con un «-» delante.": (
        "Hidden files appear first, prefixed with a “-”."
    ),
    "Mostrando archivos ocultos": "Showing hidden files",
    "Ocultando archivos ocultos": "Hiding hidden files",
    # ------------------------------------------------- 0.2.0: menú canciones
    "Mover a favoritos": "Move to favorites",
    "Quitar de favoritos": "Remove from favorites",
    "Ocultar": "Hide",
    "Mostrar": "Show",
    "Renombrar": "Rename",
    "Editar metadata": "Edit metadata",
    "Pista oculta": "Track hidden",
    "Pista visible": "Track visible",
    "Nuevo nombre:": "New name:",
    "Ya existe un archivo con ese nombre": "A file with that name already exists",
    "No se pudo renombrar: {error}": "Could not rename: {error}",
    "Renombrado a {name}": "Renamed to {name}",
    "No se encontró el archivo: {path}": "File not found: {path}",
    "¿Quitar «{name}» de la biblioteca?\n(El archivo no se borra del disco.)": (
        "Remove “{name}” from the library?\n(The file is not deleted from disk.)"
    ),
    "Pista eliminada de la biblioteca": "Track removed from the library",
    "No se pudo eliminar: {error}": "Could not remove: {error}",
    "No se pudo guardar la metadata: {error}": "Could not save metadata: {error}",
    "Metadata actualizada": "Metadata updated",
    # -------------------------------------------------- 0.2.0: editor metadata
    "Título:": "Title:",
    "Artista:": "Artist:",
    "Álbum:": "Album:",
    "Artista del álbum:": "Album artist:",
    "Año:": "Year:",
    "N.º de pista:": "Track no.:",
    "N.º de disco:": "Disc no.:",
    # ------------------------------------------------------- 0.2.0: radio
    "Editar Valores": "Edit values",
    # ------------------------------------------------ 0.2.1: historial mensual
    "&Historial": "&History",
    "Ver historial del mes": "View this month's history",
    "Historial — PyAmp": "History — PyAmp",
    "Las 10 canciones más escuchadas": "The 10 most played songs",
    "Aún no está listo :/": "Not ready yet :/",
    "Cerrar": "Close",
    "{rank}. {title} — {artist}  ({count}×)": "{rank}. {title} — {artist}  ({count}×)",
    "Tu historial del mes ya está listo": "Your monthly history is ready",
    "Pulsa para ver las 10 canciones más escuchadas del mes pasado.": (
        "Click to see the 10 most played songs from last month."
    ),
    "Ver historial": "View history",
    # ------------------------------------------------ 0.2.2: ajustes/avanzado
    "Avanzado": "Advanced",
    "Proximamente... :)": "Coming soon... :)",
    "Restaurar valores de fábrica": "Restore factory settings",
    "Borra la biblioteca de canciones, los favoritos, las listas, las emisoras de radio, los temas personalizados y todos los ajustes, incluido el idioma.\nTus archivos de música no se borran.": (
        "Deletes the song library, favorites, playlists, radio stations, custom themes "
        "and all settings, including the language.\nYour music files are not deleted."
    ),
    "¿Restaurar PyAmp a sus valores de fábrica?\n\nSe eliminarán la biblioteca de canciones, los favoritos, las listas, las emisoras de radio, los temas personalizados y todos los ajustes, incluido el idioma.\nTus archivos de música no se borran.\n\nLa app se cerrará y recibirás una notificación para abrirla de nuevo.": (
        "Restore PyAmp to factory settings?\n\n"
        "The song library, favorites, playlists, radio stations, custom themes and all "
        "settings, including the language, will be deleted.\n"
        "Your music files are not deleted.\n\n"
        "The app will close and you will receive a notification to open it again."
    ),
    "Eliminar tema": "Delete theme",
    "Nombre del tema actual": "Current theme name",
    "¿Eliminar el tema «{name}»?": "Delete the theme “{name}”?",
    "Solo se pueden renombrar los temas personalizados": "Only custom themes can be renamed",
    "Solo se pueden eliminar los temas personalizados": "Only custom themes can be deleted",
    "Tema eliminado": "Theme deleted",
    "Tema renombrado": "Theme renamed",
    # ------------------------------------------------ 0.2.1: información/instalar
    "Autor:": "Author:",
    "Sistema:": "System:",
    "Python:": "Python:",
    "Qt:": "Qt:",
    "Formato:": "Format:",
    "Código fuente (Python)": "Source code (Python)",
    "Ejecutable de Windows (.exe)": "Windows executable (.exe)",
    "Aplicación de macOS (.app)": "macOS application (.app)",
    "AppImage de Linux": "Linux AppImage",
    "Instalar": "Install",
    "Instala PyAmp en este equipo": "Install PyAmp on this computer",
    "Instalando PyAmp": "Installing PyAmp",
    "Instalación de PyAmp": "PyAmp installation",
    "Instalando PyAmp…": "Installing PyAmp…",
    "Preparando la instalación…": "Preparing installation…",
    "Copiando archivos…": "Copying files…",
    "Copiando la aplicación…": "Copying the application…",
    "Creando el acceso directo…": "Creating the shortcut…",
    "Actualizando el menú de aplicaciones…": "Updating the applications menu…",
    "Instalación completada.": "Installation complete.",
    "PyAmp se ha instalado correctamente.": "PyAmp was installed successfully.",
    "Instalación completada": "Installation complete",
    "¿Quieres eliminar el archivo instalador?\n{path}": (
        "Do you want to delete the installer file?\n{path}"
    ),
    "Archivo instalador eliminado.": "Installer file deleted.",
    "No se pudo eliminar el archivo instalador.": "Could not delete the installer file.",
    "No se pudo instalar: {error}": "Could not install: {error}",
    "No se encontró la carpeta de aplicaciones.": "The applications folder was not found.",
    "La instalación automática solo está disponible en la app empaquetada.": (
        "Automatic installation is only available in the packaged app."
    ),
    "Sistema operativo no compatible.": "Unsupported operating system.",
    "Desinstalar PyAmp": "Uninstall PyAmp",
    "Desinstala PyAmp y sus datos de este equipo": (
        "Uninstall PyAmp and its data from this computer"
    ),
    "¿Desinstalar PyAmp de este equipo?\n\nSe eliminarán la aplicación instalada, la configuración, la biblioteca, las carátulas, las letras, las descargas guardadas por PyAmp y el runtime.\nTus archivos de música no se borran.\n\nPyAmp se cerrará para completar la desinstalación.": (
        "Uninstall PyAmp from this computer?\n\nThe installed app, settings, library, "
        "covers, lyrics, files downloaded by PyAmp and the runtime will be deleted.\n"
        "Your music files are not deleted.\n\nPyAmp will close to complete the uninstall."
    ),
    "Desinstalando PyAmp al cerrar…": "Uninstalling PyAmp on exit…",
    "PyAmp se desinstalará al cerrar la aplicación.": (
        "PyAmp will be uninstalled when the app closes."
    ),
    "No se pudo preparar la desinstalación: {error}": ("Could not prepare uninstallation: {error}"),
    "PyAmp se ha desinstalado. Se eliminaron {count} archivos o carpetas.": (
        "PyAmp was uninstalled. {count} files or folders were removed."
    ),
    "No se pudo eliminar todo: {items}": "Could not delete everything: {items}",
    "No se encontró ninguna instalación de PyAmp que eliminar.": (
        "No PyAmp installation was found to remove."
    ),
    # ------------------------------------------- 0.2.3: radio/búsquedas/historial
    "Buscar en internet la canción que suena en la radio": (
        "Search the internet for the song playing on the radio"
    ),
    "Buscar canción de la radio": "Search radio song",
    "Esta función solo está disponible mientras suena la radio": (
        "This feature is only available while the radio is playing"
    ),
    "La emisora no está informando del nombre de la canción": (
        "The station is not reporting the song name"
    ),
    "Sin información de la canción": "No song information",
    "Esta emisora no envía el nombre de la canción que está sonando.": (
        "This station does not send the name of the song that is playing."
    ),
    "Buscando «{term}» en internet…": "Searching for “{term}” online…",
    "Identificando la canción de la radio…": "Identifying the radio song…",
    "Canción encontrada": "Song found",
    "Canción encontrada: {name} — {artist}": "Song found: {name} — {artist}",
    "Nombre: {name}\nArtista: {artist}\nDuración: {duration}\nEnlace: {link}": (
        "Name: {name}\nArtist: {artist}\nDuration: {duration}\nLink: {link}"
    ),
    "No se pudo buscar la canción: {error}": "Could not search for the song: {error}",
    "No se encontró la canción en internet": "The song was not found online",
    "Búsqueda de canción": "Song search",
    "Descargando «{name}» en {folder}…": "Downloading “{name}” to {folder}…",
    "Canción descargada": "Song downloaded",
    "Canción descargada: {path}": "Song downloaded: {path}",
    "Falta yt-dlp: instálalo para descargar canciones automáticamente.": (
        "yt-dlp is missing: install it to download songs automatically."
    ),
    "No se pudo descargar la canción: {error}": "Could not download the song: {error}",
    "No se encontró el archivo descargado": "The downloaded file was not found",
    "Descarga fallida": "Download failed",
    "Abrir PyAmp": "Open PyAmp",
    "Más escuchadas": "Most played",
    "Búsquedas": "Searches",
    "Canciones buscadas:": "Searched songs:",
    "Todavía no hay canciones buscadas.": "No searched songs yet.",
    "Artista: {artist}": "Artist: {artist}",
    "Duración: {duration}": "Duration: {duration}",
    "Enlace: {link}": "Link: {link}",
    "Enlace: —": "Link: —",
    "Eliminar esta búsqueda": "Delete this search",
    "Descargar esta canción": "Download this song",
    "Búsqueda eliminada": "Search deleted",
    "La búsqueda ya no existía": "The search no longer existed",
    "No se pudo eliminar la búsqueda: {error}": "Could not delete the search: {error}",
    "2 zonas (actual)": "2 zones (current)",
    "1 zona": "1 zone",
    "Forma del espectrograma: dos zonas o una sola": ("Spectrum shape: two zones or just one"),
    "Tipo de espectrograma:": "Spectrum type:",
    "¿Quieres eliminar el archivo «{name}»?": "Do you want to delete the file “{name}”?",
    "No se pudo eliminar el archivo: {error}": "Could not delete the file: {error}",
    "Archivo de lista eliminado: {name}": "Playlist file deleted: {name}",
    # -------------------------------------- 0.2.6: descargas/actualizaciones
    "Descargar canciones": "Download songs",
    "Pega un enlace de YouTube (o de otra web) para esa canción, o escribe un título para buscar. Después puedes escucharla antes de descargarla.": (
        "Paste a YouTube (or other web) link for that song, or type a title to search. "
        "You can listen before downloading."
    ),
    "https://youtube.com/watch?v=...  o  «nombre de la canción»": (
        "https://youtube.com/watch?v=...  or  “song title”"
    ),
    "Buscar": "Search",
    "Escribe algo para buscar.": "Type something to search.",
    "Escuchar": "Listen",
    "Descargar": "Download",
    "Reproduce la canción elegida antes de descargarla": (
        "Play the selected song before downloading it"
    ),
    "Guarda la canción en tu equipo": "Save the song to your computer",
    "Escribe un enlace o un título para buscar.": "Type a link or a title to search.",
    "Buscando {kind}…": "Searching {kind}…",
    "enlace": "link",
    "búsqueda": "search",
    "{count} resultado(s). Elige uno para escucharlo o descargarlo.": (
        "{count} result(s). Choose one to listen or download."
    ),
    "No se encontraron canciones para esa búsqueda.": "No songs found for that search.",
    "No se pudo buscar: {error}": "Could not search: {error}",
    "Preparando la escucha…": "Preparing playback…",
    "Reproduciendo vista previa: {title}": "Playing preview: {title}",
    "No se pudo reproducir: {error}": "Could not play: {error}",
    "(sin artista)": "(no artist)",
    "Descargar canción": "Download song",
    "Guardar en:": "Save in:",
    "Examinar…": "Browse…",
    "Elige el formato del archivo que se guardará en tu equipo.": (
        "Choose the format of the file to save on your computer."
    ),
    "M4A (mejor calidad, sin recodificar)": "M4A (best quality, no re-encoding)",
    "MP3 (recodificado, necesita FFmpeg)": "MP3 (re-encoded, needs FFmpeg)",
    "Mejor disponible (formato original)": "Best available (original format)",
    "FFmpeg no encontrado": "FFmpeg not found",
    "Para guardar en MP3 necesitas FFmpeg en el sistema. Elige M4A o instala FFmpeg.": (
        "To save as MP3 you need FFmpeg on your system. Choose M4A or install FFmpeg."
    ),
    "Editar letra": "Edit lyrics",
    "Reproduce una canción para editar su letra": "Play a song to edit its lyrics",
    "Reproduce una canción para editar su metadata": "Play a song to edit its metadata",
    "Editar o escribir la letra de la canción actual": (
        "Edit or write the lyrics of the current song"
    ),
    "Editar los datos de la canción actual (título, artista, álbum…)": (
        "Edit the current song's data (title, artist, album…)"
    ),
    "Buscar actuali&zaciones...": "Check for &updates...",
    "Comprueba en GitHub si hay una versión nueva de PyAmp": (
        "Check GitHub for a new PyAmp version"
    ),
    "Buscando actualizaciones…": "Checking for updates…",
    "Estás al día: PyAmp {version} es la última versión.": (
        "You're up to date: PyAmp {version} is the latest version."
    ),
    "No se pudo comprobar si hay actualizaciones: {error}": (
        "Could not check for updates: {error}"
    ),
    "Eliminar todas las búsquedas": "Delete all searches",
    "Borra todo el historial de búsquedas": "Delete the entire search history",
    "¿Seguro que quieres eliminar todas las búsquedas guardadas?": (
        "Are you sure you want to delete all saved searches?"
    ),
    "No se pudieron eliminar las búsquedas: {error}": ("Could not delete the searches: {error}"),
    "{count} búsquedas eliminadas": "{count} searches deleted",
    "Añadida a la biblioteca: {path}": "Added to library: {path}",
    "Descarga completada: {path}": "Download complete: {path}",
    "Descargada, pero no se pudo añadir a la biblioteca: {error}": (
        "Downloaded, but could not add to library: {error}"
    ),
    "▶ Escuchando vista previa: {name}": "▶ Playing preview: {name}",
    "Nueva versión disponible: {version}": "New version available: {version}",
    "Hay una nueva versión de PyAmp: {version}": "There is a new PyAmp version: {version}",
    "Descargar e instalar": "Download and install",
    "Abrir la página en el navegador": "Open the page in your browser",
    "Se ha descargado:\n\n{path}\n\n¿Cerrar PyAmp y abrir la nueva versión ahora?": (
        "Downloaded:\n\n{path}\n\nClose PyAmp and open the new version now?"
    ),
    "No se pudo descargar": "Could not download",
    "La descarga falló: {error}": "The download failed: {error}",
    "Esta versión no incluye notas de cambios.": "This version has no release notes.",
    "⏸ Pausar": "⏸ Pause",
    "▶ Reproducir": "▶ Play",
    "Activo por defecto: los .zip se preparan al salir de PyAmp.": "On by default: the .zip files are prepared when you quit PyAmp.",
    "Actualizar": "Update",
    "Aleatorio (multimedia)": "Shuffle (multimedia)",
    "Anterior (multimedia)": "Previous (multimedia)",
    "Audio": "Audio",
    "Automática (Bluetooth si está conectado)": "Automatic (Bluetooth if connected)",
    "Avanzar 10 segundos": "Forward 10 seconds",
    "Avanzar (multimedia)": "Fast forward (multimedia)",
    "Bajar volumen": "Volume down",
    "Bajar volumen (multimedia)": "Volume down (multimedia)",
    "Borra de golpe los tres datos principales de PyAmp.": "Deletes PyAmp's three main sets of data at once.",
    "Botón anterior": "Previous button",
    "Botón detener": "Stop button",
    "Botón pausar": "Pause button",
    "Botón reproducir": "Play button",
    "Botón reproducir/pausar": "Play/pause button",
    "Botón siguiente": "Next button",
    "Botones multimedia actualizados": "Multimedia buttons updated",
    "Botones multimedia y Bluetooth": "Multimedia and Bluetooth buttons",
    "Buscando letra…": "Searching for lyrics…",
    "Buscando letra en internet…": "Searching for lyrics online…",
    "Buscar de nuevo altavoces y auriculares conectados": "Search again for connected speakers and headphones",
    "Buscar letra en internet": "Search for lyrics online",
    "Buscar letra manualmente": "Search for lyrics manually",
    "Buscar letra manualmente…": "Search for lyrics manually…",
    "Búsqueda de canciones": "Song search",
    "Búsquedas guardadas": "Saved searches",
    "Canciones (biblioteca)": "Songs (library)",
    "Carátulas descargadas": "Downloaded covers",
    "Carátulas y letras: {size}": "Covers and lyrics: {size}",
    "Comprimiendo…": "Compressing…",
    "Comprimir ahora": "Compress now",
    "Descarga completada": "Download completed",
    "Descarga eliminada": "Download deleted",
    "Descargando {name}… {percent}%": "Downloading {name}… {percent}%",
    "Descargas": "Downloads",
    "Descargas de canciones realizadas": "Song downloads",
    "Descargas realizadas:": "Downloads made:",
    "Detener (multimedia)": "Stop (multimedia)",
    "Editar &metadata...": "Edit &metadata...",
    "Eliminado — ": "Deleted — ",
    "Eliminar datos": "Delete data",
    "Eliminar esta descarga del historial": "Remove this download from history",
    "¿Eliminar {items}?\n\nEsta acción no se puede deshacer.": "Delete {items}?\n\nThis action cannot be undone.",
    "¿Eliminar las emisoras de radio, los favoritos y las canciones de la biblioteca?\n\nEsta acción no se puede deshacer.": "Delete the radio stations, favorites and songs from the library?\n\nThis action cannot be undone.",
    "Eliminar lo seleccionado": "Delete selected",
    "Eliminar radio, favoritos y canciones": "Delete radio, favorites and songs",
    "Emisoras de radio": "Radio stations",
    "Espera a que termine la búsqueda actual…": "Wait for the current search to finish…",
    "Estará listo en {countdown}": "Ready in {countdown}",
    "Favoritos": "Favorites",
    "Fecha: {date}": "Date: {date}",
    "Guardar en": "Save to",
    "Historial de descargas": "Download history",
    "Historial de escuchadas": "Listening history",
    "Introduce solo el nombre y el artista": "Type only the name and artist",
    "La descarga ya no existía": "The download was already gone",
    "La letra está vacía": "The lyrics are empty",
    "Letra encontrada en internet": "Lyrics found online",
    "Letras guardadas": "Saved lyrics",
    "Liberados {size}": "{size} freed",
    "Lista de reproducción": "Playlist",
    "Listas guardadas (.m3u)": "Saved playlists (.m3u)",
    "Marca al menos una casilla para borrar algo.": "Tick at least one box to delete something.",
    "Marca lo que quieras borrar y pulsa el botón. Tus archivos de música no se borran.": "Tick what you want to delete and press the button. Your music files are not deleted.",
    "Marcada a {time}": "Marked at {time}",
    "No disponible: {name}": "Not available: {name}",
    "No había datos que borrar": "There was no data to delete",
    "No había nada que hacer": "There was nothing to do",
    "No hay nada grande que comprimir todavía.": "There is nothing big to compress yet.",
    "No se pudo completar el borrado: {error}": "Could not complete the deletion: {error}",
    "No se pudo eliminar la descarga: {error}": "Could not delete the download: {error}",
    "No se pudo reproducir {title}": "Could not play {title}",
    "Nombre de la canción": "Song name",
    "Origen: {source}": "Source: {source}",
    "País:": "Country:",
    "Panel de descargas": "Downloads panel",
    "Para lo que suene y reproduce esta canción": "Stops whatever is playing and plays this song",
    "Pulsa el botón del dispositivo o la combinación que quieras usar.": "Press the device button or the key combination you want to use.",
    "Pulsa para marcar el momento de esta línea": "Click to mark this line's moment",
    "Pulsa Reproducir y vuelve a pulsar la línea cuando suene": "Press Play and tap the line again when it plays",
    "Pulsa una línea mientras suena la canción para marcar su momento": "Tap a line while the song plays to mark its moment",
    "PyAmp acepta los botones multimedia habituales de auriculares y dispositivos Bluetooth (reproducir, pausar, siguiente, volumen, etc.). Aquí puedes cambiar qué hace cada botón o asignarle una combinación de teclas. Deja una casilla vacía para desactivar ese botón. La asignación se aplica a todos los dispositivos.": "PyAmp accepts the usual multimedia buttons from headphones and Bluetooth devices (play, pause, next, volume, etc.). Here you can change what each button does or assign it a key combination. Leave a box empty to disable that button. The assignment applies to all devices.",
    "Radio reconectada: {name}": "Radio reconnected: {name}",
    "Reconectando {name}…": "Reconnecting {name}…",
    "Reductor de espacio en disco": "Disk space saver",
    "Repetir (multimedia)": "Repeat (multimedia)",
    "Reproducir/Pausar": "Play/Pause",
    "Restaurados {count} archivos": "{count} files restored",
    "Restaurando…": "Restoring…",
    "Restaurar archivos comprimidos": "Restore compressed files",
    "Restaurar botones multimedia": "Reset multimedia buttons",
    "Retroceder 10 segundos": "Rewind 10 seconds",
    "Retroceder (multimedia)": "Rewind (multimedia)",
    "Salida de audio:": "Audio output:",
    "Salida de audio actualizada": "Audio output updated",
    "Salida donde suena PyAmp. En automático se usan los cascos Bluetooth si están conectados; si no, la salida del sistema.": "Where PyAmp's sound comes out. On automatic, Bluetooth headphones are used if connected; otherwise the system output.",
    "Selecciona una emisora para reproducirla": "Select a station to play it",
    "Siguiente (multimedia)": "Next (multimedia)",
    "Silenciar (multimedia)": "Mute (multimedia)",
    "Subir volumen": "Volume up",
    "Subir volumen (multimedia)": "Volume up (multimedia)",
    "Todavía no hay descargas.": "No downloads yet.",
    "Ver búsquedas": "View searches",
    "Ver descargas": "View downloads",
    "Ver: Descargar canciones": "View: Download songs",
    "Ya comprimido: {names}": "Already compressed: {names}",
    "Ya está listo :D": "It's ready :D",
    "Comprime en .zip las cachés de desarrollo y los datos de PyAmp que solo hacen falta mientras suena (carátulas y letras): al abrir la app lo necesario se descomprime y, al cerrar, se vuelve a comprimir. Las carpetas build y dist no se comprimen (son binarios ya comprimidos): se pueden eliminar porque se regeneran al compilar.": "Compresses development caches and PyAmp's data that is only needed while playing (covers and lyrics) into .zip files: whatever is needed is uncompressed when you open the app and compressed again when you close it. The build and dist folders are not compressed (they are already-compressed binaries): you can delete them because they are regenerated when you compile.",
    "Cachés de desarrollo: {names} ({size})": "Development caches: {names} ({size})",
    "Compilación: {names} ({size}) — se pueden eliminar": "Build: {names} ({size}) — can be deleted",
    "Eliminar build y dist": "Delete build and dist",
    "Se regeneran la próxima vez que compiles PyAmp.": "They are regenerated the next time you compile PyAmp.",
    "¿Eliminar las carpetas build y dist?\n\nSe regeneran al compilar PyAmp. Ahorrarás {size}.": "Delete the build and dist folders?\n\nThey are regenerated when you compile PyAmp. You will save {size}.",
    "Eliminando…": "Deleting…",
    "No hay carpetas de compilación": "There are no build folders",
    "A&yuda": "&Help",
    "Guía de inicio": "Getting started",
    "Empezar a usar PyAmp": "Start using PyAmp",
}

#: Traducciones al italiano (misma clave: la cadena española).
_IT: dict[str, str] = {
    # ------------------------------------------------------- ventana: menús
    "&Archivo": "&File",
    "Abrir &archivo(s)...": "Apri &file...",
    "Abrir &carpeta...": "Apri &cartella...",
    "Escanear &biblioteca": "Scansiona &libreria",
    "Escanear &otra carpeta...": "Scansiona &un'altra cartella...",
    "Buscar canciones...": "Cerca canzoni...",
    "Creación": "Creazione",
    "Añadida el {date}": "Aggiunta il {date}",
    "&Cargar playlist...": "&Carica playlist...",
    "&Guardar playlist como...": "&Salva playlist come...",
    "&Salir": "&Esci",
    "&Ver": "&Visualizza",
    "Canciones (&tabla)": "Brani (&tabella)",
    "F&avoritos (★)": "P&referiti (★)",
    "&Radio online": "&Radio online",
    "Mostrar es&trograma": "Mostra &spettro",
    "Mostrar &imagen": "Mostra &immagine",
    "Ventana grande": "Finestra ingrandita",
    "Ver &letra": "Vedi &testo",
    "Ver letra": "Vedi testo",
    "&Tema": "&Tema",
    "&Editar": "&Modifica",
    "&Editar letra...": "&Modifica testo...",
    "Editar o escribir la letra de la canción seleccionada": (
        "Modifica o scrivi il testo del brano selezionato"
    ),
    "&Ajustes...": "&Impostazioni...",
    # -------------------------------------------------- ventana: transporte
    "Anterior": "Precedente",
    "Siguiente": "Successivo",
    "Pista anterior": "Brano precedente",
    "Pista siguiente": "Brano successivo",
    "Reproducir/pausar": "Riproduci/pausa",
    "Pausar": "Pausa",
    "Reanudar": "Riprendi",
    "Reproducir": "Riproduci",
    "Aleatorio": "Casuale",
    "Aleatorio: siguiente pista al azar": "Casuale: riproduci il brano successivo a caso",
    "Repetir": "Ripeti",
    "Repetir: repite la pista actual una vez y se desactiva": (
        "Ripeti: riproduce il brano attuale una volta, poi si disattiva"
    ),
    "Velocidad de reproducción": "Velocità di riproduzione",
    "Velocidad de reproducción: {speed}": "Velocità di riproduzione: {speed}",
    "Velocidad {speed}": "Velocità {speed}",
    "Repetición desactivada (repetida una vez)": ("Ripetizione disattivata (riprodotto una volta)"),
    "Marcar la pista actual como favorita": "Segna il brano attuale come preferito",
    "Favorito": "Preferito",
    "Silenciar": "Muto",
    "Silenciar (mute)": "Muto",
    "Volumen": "Volume",
    "Posición": "Posizione",
    "Posición de reproducción": "Posizione di riproduzione",
    "Pista anterior (multimedia)": "Brano precedente (multimedia)",
    "Reproducir/pausar (multimedia)": "Riproduci/pausa (multimedia)",
    "Reproducir (multimedia)": "Riproduci (multimedia)",
    "Pausar (multimedia)": "Pausa (multimedia)",
    "Pista siguiente (multimedia)": "Brano successivo (multimedia)",
    # ---------------------------------------------------- ventana: estados
    "Audio no disponible": "Audio non disponibile",
    "Escaneando {folder} ...": "Scansione di {folder} ...",
    "No se encontraron archivos de audio": "Nessun file audio trovato",
    "{count} pistas añadidas": "{count} brani aggiunti",
    "Ya hay un escaneo en curso": "Una scansione è già in corso",
    "Sin carpetas guardadas — «Archivo → Escanear biblioteca»": (
        "Nessuna cartella salvata — «File → Scansiona libreria»"
    ),
    "Escaneando… {processed} archivos ({current})": "Scansione… {processed} file ({current})",
    "Biblioteca: {added} añadidas, {updated} actualizadas, {skipped} sin cambios, "
    "{removed} eliminadas": (
        "Libreria: {added} aggiunti, {updated} aggiornati, {skipped} invariati, "
        "{removed} rimossi"
    ),
    ", {errors} errores": ", {errors} errori",
    " (escaneo cancelado)": " (scansione annullata)",
    "▶ {name} ({count} pistas en cola)": "▶ {name} ({count} brani in coda)",
    "{count} pistas en cola — ▶ para reproducir": "{count} brani in coda — ▶ per riprodurre",
    "Playlist cargada ({count} pistas en cola)": "Playlist caricata ({count} brani in coda)",
    "La playlist está vacía": "La playlist è vuota",
    "Playlist guardada en {path}": "Playlist salvata in {path}",
    "Playlist vaciada": "Playlist svuotata",
    "Atajos de teclado actualizados": "Scorciatoie da tastiera aggiornate",
    "Notificaciones activadas": "Notifiche attivate",
    "Notificaciones desactivadas": "Notifiche disattivate",
    "Notificación de prueba": "Notifica di prova",
    "PyAmp funciona correctamente": "PyAmp funziona correttamente",
    "La notificación falló: {error}": "La notifica non è riuscita: {error}",
    "Notificación de prueba enviada": "Notifica di prova inviata",
    "PyAmp se ha restablecido": "PyAmp è stato ripristinato",
    "Abre de nuevo PyAmp para continuar.": "Apri di nuovo PyAmp per continuare.",
    "PyAmp restablecido. Abre de nuevo la app.": "PyAmp ripristinato. Apri di nuovo l'app.",
    "No se pudo completar el restablecimiento: {error}": (
        "Impossibile completare il ripristino: {error}"
    ),
    "Favorito no guardado: {error}": "Preferito non salvato: {error}",
    "★ Añadida a favoritos": "★ Aggiunto ai preferiti",
    "★ Quitada de favoritos": "★ Rimosso dai preferiti",
    "Espectrograma visible": "Spettro visibile",
    "Espectrograma oculto": "Spettro nascosto",
    "Imagen visible": "Immagine visibile",
    "Imagen oculta": "Immagine nascosta",
    "Aleatorio activado": "Casuale attivato",
    "Aleatorio desactivado": "Casuale disattivato",
    "Repetición activada": "Ripetizione attivata",
    "Repetición desactivada": "Ripetizione disattivata",
    "Selecciona una canción para editar su letra (o reproduce una)": (
        "Seleziona un brano per modificarne il testo (o riproduci un brano)"
    ),
    "Letra guardada en {path}": "Testo salvato in {path}",
    "▶ Saltado a {time} (letra)": "▶ Saltato a {time} (testo)",
    # ------------------------------------------------- diálogos de fichero
    "Abrir archivos de audio": "Apri file audio",
    "Archivos de audio ({filters});;Todos los archivos (*)": (
        "File audio ({filters});;Tutti i file (*)"
    ),
    "Abrir carpeta": "Apri cartella",
    "Escanear carpeta para la biblioteca": "Scansiona cartella per la libreria",
    "Cargar playlist": "Carica playlist",
    "Playlists (*.m3u *.m3u8);;Todos los archivos (*)": (
        "Playlist (*.m3u *.m3u8);;Tutti i file (*)"
    ),
    "Guardar playlist como": "Salva playlist come",
    "Playlist M3U (*.m3u);;Todos los archivos (*)": "Playlist M3U (*.m3u);;Tutti i file (*)",
    "No se pudo cargar la playlist: {error}": "Impossibile caricare la playlist: {error}",
    "No se pudo guardar la playlist: {error}": "Impossibile salvare la playlist: {error}",
    "Exportar favoritos": "Esporta preferiti",
    "Importar favoritos": "Importa preferiti",
    "Exportar la lista de favoritos a un archivo M3U": (
        "Esporta l'elenco dei preferiti in un file M3U"
    ),
    "Marcar como favoritas las canciones de un archivo M3U": (
        "Contrassegna come preferiti i brani di un file M3U"
    ),
    "Exportar lista de favoritos": "Esporta elenco preferiti",
    "Importar lista de favoritos": "Importa elenco preferiti",
    "No se pudo exportar la lista de favoritos: {error}": (
        "Impossibile esportare l'elenco dei preferiti: {error}"
    ),
    "No hay canciones favoritas para exportar.": "Non ci sono brani preferiti da esportare.",
    "Favoritos exportados en {path} ({count} canciones).": (
        "Preferiti esportati in {path} ({count} brani)."
    ),
    "Favoritos exportados en {path} (1 canción).": ("Preferiti esportati in {path} (1 brano)."),
    "No se pudo importar la lista de favoritos: {error}": (
        "Impossibile importare l'elenco dei preferiti: {error}"
    ),
    "Se marcaron {count} canciones como favoritas.": (
        "{count} brani contrassegnati come preferiti."
    ),
    "Se marcó 1 canción como favorita.": "1 brano contrassegnato come preferito.",
    "La lista no contiene canciones.": "L'elenco non contiene brani.",
    "… y {count} más": "… e altri {count}",
    "Ninguna canción de la lista está en tu biblioteca.": (
        "Nessun brano dell'elenco è nella tua libreria."
    ),
    "Estas canciones de la lista no están en tu biblioteca:\n\n{missing}": (
        "Questi brani dell'elenco non sono nella tua libreria:\n\n{missing}"
    ),
    # ------------------------------------------------------ vista Canciones
    "Nombre": "Nome",
    "Duración": "Durata",
    "Artista": "Artista",
    "Buscar nombre, artista o álbum...": "Cerca nome, artista o album...",
    "Refrescar canciones": "Aggiorna brani",
    "Catálogo cargado": "Catalogo caricato",
    "Sin resultados para «{term}»": "Nessun risultato per «{term}»",
    "Aún no hay favoritas — marca ★ en la vista Canciones": (
        "Nessun preferito — segna ★ nella vista Brani"
    ),
    "Biblioteca vacía — «Archivo → Escanear biblioteca»": (
        "Libreria vuota — «File → Scansiona libreria»"
    ),
    "{visible} de {total} canciones · {favorites} favoritas": (
        "{visible} di {total} brani · {favorites} preferiti"
    ),
    # ------------------------------------------------------ panel Biblioteca
    "Buscar título, artista o álbum...": "Cerca titolo, artista o album...",
    "Refrescar biblioteca": "Aggiorna libreria",
    "Biblioteca": "Libreria",
    "Totales de la biblioteca": "Totali della libreria",
    "(Sin artista)": "(Nessun artista)",
    "(Sin álbum)": "(Nessun album)",
    "(mostrando solo los primeros {limit} resultados)": (
        "(mostrati solo i primi {limit} risultati)"
    ),
    "{count} pistas": "{count} brani",
    "{tracks} pistas · {artists} artistas · {albums} álbumes": (
        "{tracks} brani · {artists} artisti · {albums} album"
    ),
    # -------------------------------------------------------------- Ajustes
    "Ajustes de PyAmp": "Impostazioni di PyAmp",
    "General": "Generale",
    "Idioma:": "Lingua:",
    "Idioma de la aplicación. Al aceptar, PyAmp se reinicia en el idioma elegido.": (
        "Lingua dell'applicazione. Alla conferma, PyAmp si riavvia nella lingua scelta."
    ),
    "Notificaciones": "Notifiche",
    "Apariencia": "Aspetto",
    "Atajos": "Scorciatoie",
    "Información": "Informazioni",
    "Activar notificaciones de escritorio": "Attiva le notifiche desktop",
    "Probar notificación": "Prova notifica",
    "Envía una notificación de prueba ahora": "Invia ora una notifica di prova",
    "Tema:": "Tema:",
    "Tema visual de toda la aplicación": "Tema visivo per tutta l'applicazione",
    "Mostrar espectrograma en la cabecera": "Mostra lo spettro nell'intestazione",
    "Mostrar imagen en la cabecera": "Mostra l'immagine nell'intestazione",
    "Pulsa la combinación nueva en cada recuadro. Vacío = valor por defecto.": (
        "Premi la nuova combinazione in ogni casella. Vuoto = valore predefinito."
    ),
    "Ver: Canciones": "Vedi: Brani",
    "Ver: Favoritos": "Vedi: Preferiti",
    "Ver: Radio": "Vedi: Radio",
    "Abrir archivo(s)": "Apri file",
    "Guardar playlist": "Salva playlist",
    "Ajustes": "Impostazioni",
    "Salir": "Esci",
    "Versión:": "Versione:",
    "Notificador:": "Notificatore:",
    "Biblioteca:": "Libreria:",
    "Idioma": "Lingua",
    # ---------------------------------------------------------------- radio
    "Radio online": "Radio online",
    "Radio": "Radio",
    "Emisora": "Stazione",
    "Género": "Genere",
    "País": "Paese",
    "Detener": "Ferma",
    "Añadir": "Aggiungi",
    "Editar": "Modifica",
    "Eliminar": "Rimuovi",
    "Buscar emisora, género o país...": "Cerca stazione, genere o paese...",
    "{shown} de {total} emisoras": "{shown} di {total} stazioni",
    "Selecciona una emisora": "Seleziona una stazione",
    "No hay emisoras: busca o añade una": "Nessuna stazione: cercane o aggiungine una",
    "Esa emisora ya está en la lista.": "Questa stazione è già nell'elenco.",
    "Solo se pueden editar tus emisoras": "Puoi modificare solo le tue stazioni",
    "Solo se pueden borrar tus emisoras": "Puoi eliminare solo le tue stazioni",
    "¿Eliminar «{name}»?": "Eliminare «{name}»?",
    "Reproduciendo {name}": "Riproduzione di {name}",
    "▶ {name} (radio)": "▶ {name} (radio)",
    "Radio detenida": "Radio fermata",
    "Emisora de radio": "Stazione radio",
    "Nombre:": "Nome:",
    "Dirección (URL):": "Indirizzo (URL):",
    "Género:": "Genere:",
    "Clásica": "Classica",
    "Actualidad": "Attualità",
    "Cultura": "Cultura",
    "EE. UU.": "USA",
    "Suiza": "Svizzera",
    "Francia": "Francia",
    "España": "Spagna",
    "Buscar emisoras": "Cerca stazioni",
    "Busca emisoras online de tu zona": "Cerca stazioni online vicino a te",
    "Aún no tienes emisoras. Busca las de tu zona.": (
        "Non hai ancora stazioni. Cerca quelle della tua zona."
    ),
    "Buscando emisoras…": "Ricerca stazioni…",
    "Usando tu ubicación para buscarlas…": "Uso della tua posizione per trovarle…",
    "Se encontraron {n} emisoras": "Trovate {n} stazioni",
    "No se pudieron buscar emisoras: {error}": "Impossibile cercare le stazioni: {error}",
    # ----------------------------------------------------------------- letra
    "Letra — PyAmp": "Testo — PyAmp",
    "Letra no disponible :(": "Testo non disponibile :(",
    "No se encontró letra sincronizada en internet": "Nessun testo sincronizzato trovato online",
    "No se pudo conectar con el buscador de letras. Inténtalo de nuevo.": "Impossibile connettersi alla ricerca dei testi. Riprova.",
    "No hay ninguna pista en reproducción": "Nessun brano in riproduzione",
    "No encontré «{stem}.lrc» (junto al audio o en {directory})": (
        "Non ho trovato «{stem}.lrc» (accanto all'audio o in {directory})"
    ),
    "No se pudo leer {name}: {error}": "Impossibile leggere {name}: {error}",
    "{name}: sin marcas de tiempo [mm:ss]": "{name}: senza marche temporali [mm:ss]",
    "Letra: {name}": "Testo: {name}",
    # -------------------------------------------------------- editor de letras
    "Editar letra — {title}": "Modifica testo — {title}",
    "Existente": "Esistente",
    "Nuevo": "Nuovo",
    "Formato: una línea por frase. Para sincronizar añade marcas de tiempo "
    "«[mm:ss]» al principio de cada línea.": (
        "Formato: una riga per frase. Per sincronizzare aggiungi le marche temporali "
        "«[mm:ss]» all'inizio di ogni riga."
    ),
    "Escribe aquí la letra de la canción...": "Scrivi qui il testo del brano...",
    "Guardar": "Salva",
    "No se pudo guardar": "Impossibile salvare",
    "No se pudo escribir {path}:\n{error}": "Impossibile scrivere {path}:\n{error}",
    # --------------------------------------------------- carátula / metadatos
    "Carátula": "Copertina",
    "Artista desconocido": "Artista sconosciuto",
    "Sin título": "Senza titolo",
    # --------------------------------------------------- 0.2.0: ventana/temas
    "Tamaño de la ventana:": "Dimensione della finestra:",
    "Ancho": "Larghezza",
    "Alto": "Altezza",
    "Tamaño por defecto de la ventana principal": (
        "Dimensione predefinita della finestra principale"
    ),
    "Tamaño de ventana: {width}×{height}": "Dimensione finestra: {width}×{height}",
    "Crear tema nuevo…": "Crea nuovo tema…",
    "Crear tema nuevo": "Crea nuovo tema",
    "Nombre del tema:": "Nome del tema:",
    "Mi tema": "Il mio tema",
    "Nombre para el nuevo tema": "Nome per il nuovo tema",
    "Fondo:": "Sfondo:",
    "Texto:": "Testo:",
    "Acento:": "Accento:",
    "Elegir color": "Scegli colore",
    "Mostrar archivos ocultos": "Mostra file nascosti",
    "Los archivos ocultos aparecen al principio, con un «-» delante.": (
        "I file nascosti appaiono all'inizio, preceduti da «-»."
    ),
    "Mostrando archivos ocultos": "Visualizzazione dei file nascosti",
    "Ocultando archivos ocultos": "Nascondendo i file nascosti",
    # ------------------------------------------------- 0.2.0: menú canciones
    "Mover a favoritos": "Sposta nei preferiti",
    "Quitar de favoritos": "Rimuovi dai preferiti",
    "Ocultar": "Nascondi",
    "Mostrar": "Mostra",
    "Renombrar": "Rinomina",
    "Editar metadata": "Modifica metadati",
    "Pista oculta": "Brano nascosto",
    "Pista visible": "Brano visibile",
    "Nuevo nombre:": "Nuovo nome:",
    "Ya existe un archivo con ese nombre": "Esiste già un file con quel nome",
    "No se pudo renombrar: {error}": "Impossibile rinominare: {error}",
    "Renombrado a {name}": "Rinominato in {name}",
    "No se encontró el archivo: {path}": "File non trovato: {path}",
    "¿Quitar «{name}» de la biblioteca?\n(El archivo no se borra del disco.)": (
        "Rimuovere «{name}» dalla libreria?\n(Il file non viene eliminato dal disco.)"
    ),
    "Pista eliminada de la biblioteca": "Brano rimosso dalla libreria",
    "No se pudo eliminar: {error}": "Impossibile eliminare: {error}",
    "No se pudo guardar la metadata: {error}": "Impossibile salvare i metadati: {error}",
    "Metadata actualizada": "Metadati aggiornati",
    # -------------------------------------------------- 0.2.0: editor metadata
    "Título:": "Titolo:",
    "Artista:": "Artista:",
    "Álbum:": "Album:",
    "Artista del álbum:": "Artista dell'album:",
    "Año:": "Anno:",
    "N.º de pista:": "N. brano:",
    "N.º de disco:": "N. disco:",
    # ------------------------------------------------------- 0.2.0: radio
    "Editar Valores": "Modifica valori",
    # ------------------------------------------------ 0.2.1: historial mensual
    "&Historial": "&Cronologia",
    "Ver historial del mes": "Vedi la cronologia del mese",
    "Historial — PyAmp": "Cronologia — PyAmp",
    "Las 10 canciones más escuchadas": "I 10 brani più ascoltati",
    "Aún no está listo :/": "Non è ancora pronto :/",
    "Cerrar": "Chiudi",
    "{rank}. {title} — {artist}  ({count}×)": "{rank}. {title} — {artist}  ({count}×)",
    "Tu historial del mes ya está listo": "La cronologia del mese è pronta",
    "Pulsa para ver las 10 canciones más escuchadas del mes pasado.": (
        "Premi per vedere i 10 brani più ascoltati del mese scorso."
    ),
    "Ver historial": "Vedi cronologia",
    # ------------------------------------------------ 0.2.2: ajustes/avanzado
    "Avanzado": "Avanzate",
    "Proximamente... :)": "Prossimamente... :)",
    "Restaurar valores de fábrica": "Ripristina valori di fabbrica",
    "Borra la biblioteca de canciones, los favoritos, las listas, las emisoras de radio, los temas personalizados y todos los ajustes, incluido el idioma.\nTus archivos de música no se borran.": (
        "Elimina la libreria dei brani, i preferiti, le playlist, le emittenti radio, "
        "i temi personalizzati e tutte le impostazioni, inclusa la lingua.\n"
        "I file musicali non vengono eliminati."
    ),
    "¿Restaurar PyAmp a sus valores de fábrica?\n\nSe eliminarán la biblioteca de canciones, los favoritos, las listas, las emisoras de radio, los temas personalizados y todos los ajustes, incluido el idioma.\nTus archivos de música no se borran.\n\nLa app se cerrará y recibirás una notificación para abrirla de nuevo.": (
        "Ripristinare PyAmp ai valori di fabbrica?\n\n"
        "Verranno eliminati la libreria dei brani, i preferiti, le playlist, le emittenti "
        "radio, i temi personalizzati e tutte le impostazioni, inclusa la lingua.\n"
        "I file musicali non vengono eliminati.\n\n"
        "L'app si chiuderà e riceverai una notifica per aprirla di nuovo."
    ),
    "Eliminar tema": "Elimina tema",
    "Nombre del tema actual": "Nome del tema attuale",
    "¿Eliminar el tema «{name}»?": "Eliminare il tema «{name}»?",
    "Solo se pueden renombrar los temas personalizados": (
        "Solo i temi personalizzati possono essere rinominati"
    ),
    "Solo se pueden eliminar los temas personalizados": (
        "Solo i temi personalizzati possono essere eliminati"
    ),
    "Tema eliminado": "Tema eliminato",
    "Tema renombrado": "Tema rinominato",
    # ------------------------------------------------ 0.2.1: información/instalar
    "Autor:": "Autore:",
    "Sistema:": "Sistema:",
    "Python:": "Python:",
    "Qt:": "Qt:",
    "Formato:": "Formato:",
    "Código fuente (Python)": "Codice sorgente (Python)",
    "Ejecutable de Windows (.exe)": "Eseguibile di Windows (.exe)",
    "Aplicación de macOS (.app)": "Applicazione macOS (.app)",
    "AppImage de Linux": "AppImage per Linux",
    "Instalar": "Installa",
    "Instala PyAmp en este equipo": "Installa PyAmp su questo computer",
    "Instalando PyAmp": "Installazione di PyAmp",
    "Instalación de PyAmp": "Installazione di PyAmp",
    "Instalando PyAmp…": "Installazione di PyAmp…",
    "Preparando la instalación…": "Preparazione dell'installazione…",
    "Copiando archivos…": "Copia dei file…",
    "Copiando la aplicación…": "Copia dell'applicazione…",
    "Creando el acceso directo…": "Creazione del collegamento…",
    "Actualizando el menú de aplicaciones…": "Aggiornamento del menu delle applicazioni…",
    "Instalación completada.": "Installazione completata.",
    "PyAmp se ha instalado correctamente.": "PyAmp è stato installato correttamente.",
    "Instalación completada": "Installazione completata",
    "¿Quieres eliminar el archivo instalador?\n{path}": (
        "Vuoi eliminare il file di installazione?\n{path}"
    ),
    "Archivo instalador eliminado.": "File di installazione eliminato.",
    "No se pudo eliminar el archivo instalador.": (
        "Impossibile eliminare il file di installazione."
    ),
    "No se pudo instalar: {error}": "Impossibile installare: {error}",
    "No se encontró la carpeta de aplicaciones.": "Cartella delle applicazioni non trovata.",
    "La instalación automática solo está disponible en la app empaquetada.": (
        "L'installazione automatica è disponibile solo nell'app pacchettizzata."
    ),
    "Sistema operativo no compatible.": "Sistema operativo non supportato.",
    "Desinstalar PyAmp": "Disinstalla PyAmp",
    "Desinstala PyAmp y sus datos de este equipo": (
        "Disinstalla PyAmp e i suoi dati da questo computer"
    ),
    "¿Desinstalar PyAmp de este equipo?\n\nSe eliminarán la aplicación instalada, la configuración, la biblioteca, las carátulas, las letras, las descargas guardadas por PyAmp y el runtime.\nTus archivos de música no se borran.\n\nPyAmp se cerrará para completar la desinstalación.": (
        "Disinstallare PyAmp da questo computer?\n\nVerranno eliminati l'app installata, "
        "le impostazioni, la libreria, le copertine, i testi, i file scaricati da PyAmp "
        "e il runtime.\nI file musicali non vengono eliminati.\n\n"
        "PyAmp verrà chiuso per completare la disinstallazione."
    ),
    "Desinstalando PyAmp al cerrar…": "Disinstallazione di PyAmp alla chiusura…",
    "PyAmp se desinstalará al cerrar la aplicación.": (
        "PyAmp verrà disinstallato alla chiusura dell'app."
    ),
    "No se pudo preparar la desinstalación: {error}": (
        "Impossibile preparare la disinstallazione: {error}"
    ),
    "PyAmp se ha desinstalado. Se eliminaron {count} archivos o carpetas.": (
        "PyAmp è stato disinstallato. Sono stati eliminati {count} file o cartelle."
    ),
    "No se pudo eliminar todo: {items}": "Impossibile eliminare tutto: {items}",
    "No se encontró ninguna instalación de PyAmp que eliminar.": (
        "Nessuna installazione di PyAmp trovata da rimuovere."
    ),
    # ------------------------------------------- 0.2.3: radio/búsquedas/historial
    "Buscar en internet la canción que suena en la radio": (
        "Cerca su internet la canzone che suona alla radio"
    ),
    "Buscar canción de la radio": "Cerca canzone della radio",
    "Esta función solo está disponible mientras suena la radio": (
        "Questa funzione è disponibile solo mentre suona la radio"
    ),
    "La emisora no está informando del nombre de la canción": (
        "La stazione non sta comunicando il nome della canzone"
    ),
    "Sin información de la canción": "Nessuna informazione sulla canzone",
    "Esta emisora no envía el nombre de la canción que está sonando.": (
        "Questa stazione non invia il nome della canzone in riproduzione."
    ),
    "Buscando «{term}» en internet…": "Ricerca di «{term}» su internet…",
    "Identificando la canción de la radio…": "Identificazione della canzone radio…",
    "Canción encontrada": "Canzone trovata",
    "Canción encontrada: {name} — {artist}": "Canzone trovata: {name} — {artist}",
    "Nombre: {name}\nArtista: {artist}\nDuración: {duration}\nEnlace: {link}": (
        "Nome: {name}\nArtista: {artist}\nDurata: {duration}\nLink: {link}"
    ),
    "No se pudo buscar la canción: {error}": "Impossibile cercare la canzone: {error}",
    "No se encontró la canción en internet": "La canzone non è stata trovata su internet",
    "Búsqueda de canción": "Ricerca canzone",
    "Descargando «{name}» en {folder}…": "Download di «{name}» in {folder}…",
    "Canción descargada": "Canzone scaricata",
    "Canción descargada: {path}": "Canzone scaricata: {path}",
    "Falta yt-dlp: instálalo para descargar canciones automáticamente.": (
        "Manca yt-dlp: installalo per scaricare le canzoni automaticamente."
    ),
    "No se pudo descargar la canción: {error}": "Impossibile scaricare la canzone: {error}",
    "No se encontró el archivo descargado": "Il file scaricato non è stato trovato",
    "Descarga fallida": "Download fallito",
    "Abrir PyAmp": "Apri PyAmp",
    "Más escuchadas": "Più ascoltate",
    "Búsquedas": "Ricerche",
    "Canciones buscadas:": "Canzoni cercate:",
    "Todavía no hay canciones buscadas.": "Non ci sono ancora canzoni cercate.",
    "Artista: {artist}": "Artista: {artist}",
    "Duración: {duration}": "Durata: {duration}",
    "Enlace: {link}": "Link: {link}",
    "Enlace: —": "Link: —",
    "Eliminar esta búsqueda": "Elimina questa ricerca",
    "Descargar esta canción": "Scarica questa canzone",
    "Búsqueda eliminada": "Ricerca eliminata",
    "La búsqueda ya no existía": "La ricerca non esisteva più",
    "No se pudo eliminar la búsqueda: {error}": "Impossibile eliminare la ricerca: {error}",
    "2 zonas (actual)": "2 zone (attuale)",
    "1 zona": "1 zona",
    "Forma del espectrograma: dos zonas o una sola": ("Forma dello spettro: due zone o una sola"),
    "Tipo de espectrograma:": "Tipo di spettro:",
    "¿Quieres eliminar el archivo «{name}»?": "Vuoi eliminare il file «{name}»?",
    "No se pudo eliminar el archivo: {error}": "Impossibile eliminare il file: {error}",
    "Archivo de lista eliminado: {name}": "File della playlist eliminato: {name}",
    # -------------------------------------- 0.2.6: download/aggiornamenti
    "Descargar canciones": "Scarica canzoni",
    "Pega un enlace de YouTube (o de otra web) para esa canción, o escribe un título para buscar. Después puedes escucharla antes de descargarla.": (
        "Incolla un link di YouTube (o di altro sito) per quella canzone, o scrivi un "
        "titolo per cercare. Puoi ascoltarla prima di scaricarla."
    ),
    "https://youtube.com/watch?v=...  o  «nombre de la canción»": (
        "https://youtube.com/watch?v=...  o  «titolo della canzone»"
    ),
    "Buscar": "Cerca",
    "Escribe algo para buscar.": "Scrivi qualcosa per cercare.",
    "Escuchar": "Ascolta",
    "Descargar": "Scarica",
    "Reproduce la canción elegida antes de descargarla": (
        "Riproduci la canzone scelta prima di scaricarla"
    ),
    "Guarda la canción en tu equipo": "Salva la canzone sul tuo computer",
    "Escribe un enlace o un título para buscar.": "Scrivi un link o un titolo per cercare.",
    "Buscando {kind}…": "Ricerca di {kind}…",
    "enlace": "link",
    "búsqueda": "ricerca",
    "{count} resultado(s). Elige uno para escucharlo o descargarlo.": (
        "{count} risultato/i. Scegline uno per ascoltarlo o scaricarlo."
    ),
    "No se encontraron canciones para esa búsqueda.": (
        "Nessuna canzone trovata per questa ricerca."
    ),
    "No se pudo buscar: {error}": "Impossibile cercare: {error}",
    "Preparando la escucha…": "Preparazione della riproduzione…",
    "Reproduciendo vista previa: {title}": "Riproduzione dell'anteprima: {title}",
    "No se pudo reproducir: {error}": "Impossibile riprodurre: {error}",
    "(sin artista)": "(senza artista)",
    "Descargar canción": "Scarica canzone",
    "Guardar en:": "Salva in:",
    "Examinar…": "Sfoglia…",
    "Elige el formato del archivo que se guardará en tu equipo.": (
        "Scegli il formato del file da salvare sul computer."
    ),
    "M4A (mejor calidad, sin recodificar)": "M4A (miglior qualità, senza ricodifica)",
    "MP3 (recodificado, necesita FFmpeg)": "MP3 (ricodificato, richiede FFmpeg)",
    "Mejor disponible (formato original)": "Migliore disponibile (formato originale)",
    "FFmpeg no encontrado": "FFmpeg non trovato",
    "Para guardar en MP3 necesitas FFmpeg en el sistema. Elige M4A o instala FFmpeg.": (
        "Per salvare in MP3 serve FFmpeg sul sistema. Scegli M4A o installa FFmpeg."
    ),
    "Editar letra": "Modifica testo",
    "Reproduce una canción para editar su letra": "Riproduci una canzone per modificarne il testo",
    "Reproduce una canción para editar su metadata": (
        "Riproduci una canzone per modificarne i metadati"
    ),
    "Editar o escribir la letra de la canción actual": (
        "Modifica o scrivi il testo della canzone corrente"
    ),
    "Editar los datos de la canción actual (título, artista, álbum…)": (
        "Modifica i dati della canzone corrente (titolo, artista, album…)"
    ),
    "Buscar actuali&zaciones...": "Cerca &aggiornamenti...",
    "Comprueba en GitHub si hay una versión nueva de PyAmp": (
        "Controlla su GitHub se c'è una nuova versione di PyAmp"
    ),
    "Buscando actualizaciones…": "Ricerca aggiornamenti…",
    "Estás al día: PyAmp {version} es la última versión.": (
        "Sei aggiornato: PyAmp {version} è l'ultima versione."
    ),
    "No se pudo comprobar si hay actualizaciones: {error}": (
        "Impossibile controllare gli aggiornamenti: {error}"
    ),
    "Eliminar todas las búsquedas": "Elimina tutte le ricerche",
    "Borra todo el historial de búsquedas": "Cancella tutto lo storico delle ricerche",
    "¿Seguro que quieres eliminar todas las búsquedas guardadas?": (
        "Sei sicuro di voler eliminare tutte le ricerche salvate?"
    ),
    "No se pudieron eliminar las búsquedas: {error}": (
        "Impossibile eliminare le ricerche: {error}"
    ),
    "{count} búsquedas eliminadas": "{count} ricerche eliminate",
    "Añadida a la biblioteca: {path}": "Aggiunta alla libreria: {path}",
    "Descarga completada: {path}": "Download completato: {path}",
    "Descargada, pero no se pudo añadir a la biblioteca: {error}": (
        "Scaricata, ma impossibile aggiungerla alla libreria: {error}"
    ),
    "▶ Escuchando vista previa: {name}": "▶ Riproduzione anteprima: {name}",
    "Nueva versión disponible: {version}": "Nuova versione disponibile: {version}",
    "Hay una nueva versión de PyAmp: {version}": "C'è una nuova versione di PyAmp: {version}",
    "Descargar e instalar": "Scarica e installa",
    "Abrir la página en el navegador": "Apri la pagina nel browser",
    "Se ha descargado:\n\n{path}\n\n¿Cerrar PyAmp y abrir la nueva versión ahora?": (
        "Scaricato:\n\n{path}\n\nChiudere PyAmp e aprire la nuova versione adesso?"
    ),
    "No se pudo descargar": "Impossibile scaricare",
    "La descarga falló: {error}": "Il download non è riuscito: {error}",
    "Esta versión no incluye notas de cambios.": "Questa versione non include note di rilascio.",
    "⏸ Pausar": "⏸ Pausa",
    "▶ Reproducir": "▶ Riproduci",
    "Activo por defecto: los .zip se preparan al salir de PyAmp.": "Attivo di default: i file .zip si preparano all'uscita da PyAmp.",
    "Actualizar": "Aggiorna",
    "Aleatorio (multimedia)": "Casuale (multimedia)",
    "Anterior (multimedia)": "Precedente (multimedia)",
    "Audio": "Audio",
    "Automática (Bluetooth si está conectado)": "Automatica (Bluetooth se connesso)",
    "Avanzar 10 segundos": "Avanti 10 secondi",
    "Avanzar (multimedia)": "Avanzamento (multimedia)",
    "Bajar volumen": "Abbassa volume",
    "Bajar volumen (multimedia)": "Abbassa volume (multimedia)",
    "Borra de golpe los tres datos principales de PyAmp.": "Cancella in un colpo solo i tre dati principali di PyAmp.",
    "Botón anterior": "Pulsante precedente",
    "Botón detener": "Pulsante stop",
    "Botón pausar": "Pulsante pausa",
    "Botón reproducir": "Pulsante riproduci",
    "Botón reproducir/pausar": "Pulsante riproduci/pausa",
    "Botón siguiente": "Pulsante successivo",
    "Botones multimedia actualizados": "Pulsanti multimediali aggiornati",
    "Botones multimedia y Bluetooth": "Pulsanti multimediali e Bluetooth",
    "Buscando letra…": "Ricerca del testo…",
    "Buscando letra en internet…": "Ricerca del testo su internet…",
    "Buscar de nuevo altavoces y auriculares conectados": "Cerca di nuovo altoparlanti e cuffie collegati",
    "Buscar letra en internet": "Cerca il testo su internet",
    "Buscar letra manualmente": "Cerca il testo manualmente",
    "Buscar letra manualmente…": "Cerca il testo manualmente…",
    "Búsqueda de canciones": "Ricerca di canzoni",
    "Búsquedas guardadas": "Ricerche salvate",
    "Canciones (biblioteca)": "Canzoni (libreria)",
    "Carátulas descargadas": "Copertine scaricate",
    "Carátulas y letras: {size}": "Copertine e testi: {size}",
    "Comprimiendo…": "Compressione…",
    "Comprimir ahora": "Comprimi ora",
    "Descarga completada": "Download completato",
    "Descarga eliminada": "Download eliminato",
    "Descargando {name}… {percent}%": "Download di {name}… {percent}%",
    "Descargas": "Download",
    "Descargas de canciones realizadas": "Download di canzoni",
    "Descargas realizadas:": "Download effettuati:",
    "Detener (multimedia)": "Stop (multimedia)",
    "Editar &metadata...": "Modifica &metadata...",
    "Eliminado — ": "Eliminato — ",
    "Eliminar datos": "Elimina dati",
    "Eliminar esta descarga del historial": "Elimina questo download dalla cronologia",
    "¿Eliminar {items}?\n\nEsta acción no se puede deshacer.": "Eliminare {items}?\n\nQuesta azione non può essere annullata.",
    "¿Eliminar las emisoras de radio, los favoritos y las canciones de la biblioteca?\n\nEsta acción no se puede deshacer.": "Eliminare le stazioni radio, i preferiti e le canzoni dalla libreria?\n\nQuesta azione non può essere annullata.",
    "Eliminar lo seleccionado": "Elimina selezionato",
    "Eliminar radio, favoritos y canciones": "Elimina radio, preferiti e canzoni",
    "Emisoras de radio": "Stazioni radio",
    "Espera a que termine la búsqueda actual…": "Attendi che finisca la ricerca attuale…",
    "Estará listo en {countdown}": "Sarà pronto tra {countdown}",
    "Favoritos": "Preferiti",
    "Fecha: {date}": "Data: {date}",
    "Guardar en": "Salva in",
    "Historial de descargas": "Cronologia dei download",
    "Historial de escuchadas": "Cronologia di ascolto",
    "Introduce solo el nombre y el artista": "Inserisci solo nome e artista",
    "La descarga ya no existía": "Il download non esisteva più",
    "La letra está vacía": "Il testo è vuoto",
    "Letra encontrada en internet": "Testo trovato su internet",
    "Letras guardadas": "Testi salvati",
    "Liberados {size}": "{size} liberati",
    "Lista de reproducción": "Playlist",
    "Listas guardadas (.m3u)": "Playlist salvate (.m3u)",
    "Marca al menos una casilla para borrar algo.": "Spunta almeno una casella per eliminare qualcosa.",
    "Marca lo que quieras borrar y pulsa el botón. Tus archivos de música no se borran.": "Spunta ciò che vuoi eliminare e premi il pulsante. I tuoi file musicali non vengono eliminati.",
    "Marcada a {time}": "Segnata a {time}",
    "No disponible: {name}": "Non disponibile: {name}",
    "No había datos que borrar": "Non c'erano dati da eliminare",
    "No había nada que hacer": "Non c'era nulla da fare",
    "No hay nada grande que comprimir todavía.": "Non c'è ancora nulla di grande da comprimere.",
    "No se pudo completar el borrado: {error}": "Impossibile completare l'eliminazione: {error}",
    "No se pudo eliminar la descarga: {error}": "Impossibile eliminare il download: {error}",
    "No se pudo reproducir {title}": "Impossibile riprodurre {title}",
    "Nombre de la canción": "Nome della canzone",
    "Origen: {source}": "Origine: {source}",
    "País:": "Paese:",
    "Panel de descargas": "Pannello download",
    "Para lo que suene y reproduce esta canción": "Ferma ciò che sta suonando e riproduce questa canzone",
    "Pulsa el botón del dispositivo o la combinación que quieras usar.": "Premi il pulsante del dispositivo o la combinazione che vuoi usare.",
    "Pulsa para marcar el momento de esta línea": "Clicca per segnare il momento di questa riga",
    "Pulsa Reproducir y vuelve a pulsar la línea cuando suene": "Premi Riproduci e premi di nuovo la riga quando viene cantata",
    "Pulsa una línea mientras suena la canción para marcar su momento": "Premi una riga mentre suona la canzone per segnarne il momento",
    "PyAmp acepta los botones multimedia habituales de auriculares y dispositivos Bluetooth (reproducir, pausar, siguiente, volumen, etc.). Aquí puedes cambiar qué hace cada botón o asignarle una combinación de teclas. Deja una casilla vacía para desactivar ese botón. La asignación se aplica a todos los dispositivos.": "PyAmp accetta i pulsanti multimediali abituali di auricolari e dispositivi Bluetooth (riproduci, pausa, successivo, volume, ecc.). Qui puoi cambiare cosa fa ogni pulsante o assegnargli una combinazione di tasti. Lascia una casella vuota per disattivare quel pulsante. L'assegnazione vale per tutti i dispositivi.",
    "Radio reconectada: {name}": "Radio riconnessa: {name}",
    "Reconectando {name}…": "Riconnessione di {name}…",
    "Reductor de espacio en disco": "Risparmio di spazio su disco",
    "Repetir (multimedia)": "Ripeti (multimedia)",
    "Reproducir/Pausar": "Riproduci/Pausa",
    "Restaurados {count} archivos": "{count} file ripristinati",
    "Restaurando…": "Ripristino…",
    "Restaurar archivos comprimidos": "Ripristina i file compressi",
    "Restaurar botones multimedia": "Ripristina pulsanti multimediali",
    "Retroceder 10 segundos": "Indietro 10 secondi",
    "Retroceder (multimedia)": "Riavvolgi (multimedia)",
    "Salida de audio:": "Uscita audio:",
    "Salida de audio actualizada": "Uscita audio aggiornata",
    "Salida donde suena PyAmp. En automático se usan los cascos Bluetooth si están conectados; si no, la salida del sistema.": "Da dove esce il suono di PyAmp. In automatico si usano le cuffie Bluetooth se collegate; altrimenti l'uscita di sistema.",
    "Selecciona una emisora para reproducirla": "Seleziona una stazione per riprodurla",
    "Siguiente (multimedia)": "Successivo (multimedia)",
    "Silenciar (multimedia)": "Silenzia (multimedia)",
    "Subir volumen": "Alza volume",
    "Subir volumen (multimedia)": "Alza volume (multimedia)",
    "Todavía no hay descargas.": "Nessun download ancora.",
    "Ver búsquedas": "Vedi ricerche",
    "Ver descargas": "Vedi download",
    "Ver: Descargar canciones": "Vedi: Scarica canzoni",
    "Ya comprimido: {names}": "Già compressi: {names}",
    "Ya está listo :D": "È pronto :D",
    "Comprime en .zip las cachés de desarrollo y los datos de PyAmp que solo hacen falta mientras suena (carátulas y letras): al abrir la app lo necesario se descomprime y, al cerrar, se vuelve a comprimir. Las carpetas build y dist no se comprimen (son binarios ya comprimidos): se pueden eliminar porque se regeneran al compilar.": "Comprime in .zip le cache di sviluppo e i dati di PyAmp che servono solo durante la riproduzione (copertine e testi): all'apertura dell'app ciò che serve viene decompresso e, alla chiusura, ricompresso. Le cartelle build e dist non vengono compressi (sono binari già compressi): puoi eliminarle perché vengono rigenerate alla compilazione.",
    "Cachés de desarrollo: {names} ({size})": "Cache di sviluppo: {names} ({size})",
    "Compilación: {names} ({size}) — se pueden eliminar": "Build: {names} ({size}) — può essere eliminata",
    "Eliminar build y dist": "Elimina build e dist",
    "Se regeneran la próxima vez que compiles PyAmp.": "Vengono rigenerate la prossima volta che compili PyAmp.",
    "¿Eliminar las carpetas build y dist?\n\nSe regeneran al compilar PyAmp. Ahorrarás {size}.": "Eliminare le cartelle build e dist?\n\nVengono rigenerate alla compilazione di PyAmp. Risparmierai {size}.",
    "Eliminando…": "Eliminazione…",
    "No hay carpetas de compilación": "Non ci sono cartelle di build",
    "A&yuda": "&Aiuto",
    "Guía de inicio": "Guida introduttiva",
    "Empezar a usar PyAmp": "Inizia a usare PyAmp",
}

#: Traducciones al árabe (misma clave: la cadena española).
_AR: dict[str, str] = {
    # ------------------------------------------------------- ventana: menús
    "&Archivo": "&ملف",
    "Abrir &archivo(s)...": "فتح &ملف...",
    "Abrir &carpeta...": "فتح &مجلد...",
    "Escanear &biblioteca": "فحص &المكتبة",
    "Escanear &otra carpeta...": "فحص &مجلد آخر...",
    "Buscar canciones...": "البحث عن أغانٍ...",
    "Creación": "تاريخ الإنشاء",
    "Añadida el {date}": "أُضيفت في {date}",
    "&Cargar playlist...": "&تحميل قائمة التشغيل...",
    "&Guardar playlist como...": "&حفظ قائمة التشغيل باسم...",
    "&Salir": "&خروج",
    "&Ver": "&عرض",
    "Canciones (&tabla)": "الأغاني (&جدول)",
    "F&avoritos (★)": "الم&فضلة (★)",
    "&Radio online": "&راديو عبر الإنترنت",
    "Mostrar es&trograma": "إظهار ال&طيف",
    "Mostrar &imagen": "إظهار ال&صورة",
    "Ventana grande": "نافذة كبيرة",
    "Ver &letra": "عرض ال&كلمات",
    "Ver letra": "عرض الكلمات",
    "&Tema": "&السمة",
    "&Editar": "&تحرير",
    "&Editar letra...": "&تحرير الكلمات...",
    "Editar o escribir la letra de la canción seleccionada": (
        "تحرير أو كتابة كلمات الأغنية المحددة"
    ),
    "&Ajustes...": "&الإعدادات...",
    # -------------------------------------------------- ventana: transporte
    "Anterior": "السابق",
    "Siguiente": "التالي",
    "Pista anterior": "المقطع السابق",
    "Pista siguiente": "المقطع التالي",
    "Reproducir/pausar": "تشغيل/إيقاف مؤقت",
    "Pausar": "إيقاف مؤقت",
    "Reanudar": "استئناف",
    "Reproducir": "تشغيل",
    "Aleatorio": "عشوائي",
    "Aleatorio: siguiente pista al azar": "عشوائي: تشغيل المقطع التالي عشوائياً",
    "Repetir": "تكرار",
    "Repetir: repite la pista actual una vez y se desactiva": (
        "تكرار: يعيد المقطع الحالي مرة واحدة ثم يتوقف"
    ),
    "Velocidad de reproducción": "سرعة التشغيل",
    "Velocidad de reproducción: {speed}": "سرعة التشغيل: {speed}",
    "Velocidad {speed}": "السرعة {speed}",
    "Repetición desactivada (repetida una vez)": "تم إيقاف التكرار (أُعيد مرة واحدة)",
    "Marcar la pista actual como favorita": "وضع علامة على المقطع الحالي كمفضل",
    "Favorito": "مفضل",
    "Silenciar": "كتم",
    "Silenciar (mute)": "كتم الصوت",
    "Volumen": "مستوى الصوت",
    "Posición": "الموضع",
    "Posición de reproducción": "موضع التشغيل",
    "Pista anterior (multimedia)": "المقطع السابق (وسائط)",
    "Reproducir/pausar (multimedia)": "تشغيل/إيقاف مؤقت (وسائط)",
    "Reproducir (multimedia)": "تشغيل (وسائط)",
    "Pausar (multimedia)": "إيقاف مؤقت (وسائط)",
    "Pista siguiente (multimedia)": "المقطع التالي (وسائط)",
    # ---------------------------------------------------- ventana: estados
    "Audio no disponible": "الصوت غير متاح",
    "Escaneando {folder} ...": "جارٍ فحص {folder} ...",
    "No se encontraron archivos de audio": "لم يتم العثور على ملفات صوتية",
    "{count} pistas añadidas": "تمت إضافة {count} مقطعاً",
    "Ya hay un escaneo en curso": "هناك فحص قيد التنفيذ بالفعل",
    "Sin carpetas guardadas — «Archivo → Escanear biblioteca»": (
        "لا توجد مجلدات محفوظة — «ملف ← فحص المكتبة»"
    ),
    "Escaneando… {processed} archivos ({current})": "جارٍ الفحص… {processed} ملفاً ({current})",
    "Biblioteca: {added} añadidas, {updated} actualizadas, {skipped} sin cambios, "
    "{removed} eliminadas": (
        "المكتبة: {added} مضافة، {updated} محدّثة، {skipped} دون تغيير، {removed} محذوفة"
    ),
    ", {errors} errores": "، {errors} أخطاء",
    " (escaneo cancelado)": " (تم إلغاء الفحص)",
    "▶ {name} ({count} pistas en cola)": "▶ {name} ({count} مقطعاً في قائمة الانتظار)",
    "{count} pistas en cola — ▶ para reproducir": ("{count} مقطعاً في قائمة الانتظار — ▶ للتشغيل"),
    "Playlist cargada ({count} pistas en cola)": (
        "تم تحميل قائمة التشغيل ({count} مقطعاً في قائمة الانتظار)"
    ),
    "La playlist está vacía": "قائمة التشغيل فارغة",
    "Playlist guardada en {path}": "تم حفظ قائمة التشغيل في {path}",
    "Playlist vaciada": "تم تفريغ قائمة التشغيل",
    "Atajos de teclado actualizados": "تم تحديث اختصارات لوحة المفاتيح",
    "Notificaciones activadas": "تم تفعيل الإشعارات",
    "Notificaciones desactivadas": "تم تعطيل الإشعارات",
    "Notificación de prueba": "إشعار تجريبي",
    "PyAmp funciona correctamente": "PyAmp يعمل بشكل صحيح",
    "La notificación falló: {error}": "فشل الإشعار: {error}",
    "Notificación de prueba enviada": "تم إرسال الإشعار التجريبي",
    "PyAmp se ha restablecido": "تمت إعادة ضبط PyAmp",
    "Abre de nuevo PyAmp para continuar.": "افتح PyAmp مرة أخرى للمتابعة.",
    "PyAmp restablecido. Abre de nuevo la app.": "تمت إعادة ضبط PyAmp. افتح التطبيق مرة أخرى.",
    "No se pudo completar el restablecimiento: {error}": "تعذر إكمال إعادة الضبط: {error}",
    "Favorito no guardado: {error}": "لم يتم حفظ المفضلة: {error}",
    "★ Añadida a favoritos": "★ أُضيف إلى المفضلة",
    "★ Quitada de favoritos": "★ أُزيل من المفضلة",
    "Espectrograma visible": "الطيف ظاهر",
    "Espectrograma oculto": "الطيف مخفي",
    "Imagen visible": "الصورة ظاهرة",
    "Imagen oculta": "الصورة مخفية",
    "Aleatorio activado": "تم تفعيل العشوائي",
    "Aleatorio desactivado": "تم إيقاف العشوائي",
    "Repetición activada": "تم تفعيل التكرار",
    "Repetición desactivada": "تم إيقاف التكرار",
    "Selecciona una canción para editar su letra (o reproduce una)": (
        "اختر أغنية لتحرير كلماتها (أو شغّل واحدة)"
    ),
    "Letra guardada en {path}": "تم حفظ الكلمات في {path}",
    "▶ Saltado a {time} (letra)": "▶ تم الانتقال إلى {time} (الكلمات)",
    # ------------------------------------------------- diálogos de fichero
    "Abrir archivos de audio": "فتح ملفات صوتية",
    "Archivos de audio ({filters});;Todos los archivos (*)": (
        "ملفات صوتية ({filters});;كل الملفات (*)"
    ),
    "Abrir carpeta": "فتح مجلد",
    "Escanear carpeta para la biblioteca": "فحص مجلد للمكتبة",
    "Cargar playlist": "تحميل قائمة التشغيل",
    "Playlists (*.m3u *.m3u8);;Todos los archivos (*)": (
        "قوائم التشغيل (*.m3u *.m3u8);;كل الملفات (*)"
    ),
    "Guardar playlist como": "حفظ قائمة التشغيل باسم",
    "Playlist M3U (*.m3u);;Todos los archivos (*)": "قائمة تشغيل M3U (*.m3u);;كل الملفات (*)",
    "No se pudo cargar la playlist: {error}": "تعذّر تحميل قائمة التشغيل: {error}",
    "No se pudo guardar la playlist: {error}": "تعذّر حفظ قائمة التشغيل: {error}",
    "Exportar favoritos": "تصدير المفضلة",
    "Importar favoritos": "استيراد المفضلة",
    "Exportar la lista de favoritos a un archivo M3U": ("تصدير قائمة المفضلة إلى ملف M3U"),
    "Marcar como favoritas las canciones de un archivo M3U": ("وضع علامة مفضلة على أغاني ملف M3U"),
    "Exportar lista de favoritos": "تصدير قائمة المفضلة",
    "Importar lista de favoritos": "استيراد قائمة المفضلة",
    "No se pudo exportar la lista de favoritos: {error}": ("تعذّر تصدير قائمة المفضلة: {error}"),
    "No hay canciones favoritas para exportar.": "لا توجد أغانٍ مفضلة للتصدير.",
    "Favoritos exportados en {path} ({count} canciones).": (
        "تم تصدير المفضلة إلى {path} ({count} أغنية)."
    ),
    "Favoritos exportados en {path} (1 canción).": ("تم تصدير المفضلة إلى {path} (أغنية واحدة)."),
    "No se pudo importar la lista de favoritos: {error}": ("تعذّر استيراد قائمة المفضلة: {error}"),
    "Se marcaron {count} canciones como favoritas.": ("تم وضع علامة مفضلة على {count} أغنية."),
    "Se marcó 1 canción como favorita.": "تم وضع علامة مفضلة على أغنية واحدة.",
    "La lista no contiene canciones.": "القائمة لا تحتوي على أغانٍ.",
    "… y {count} más": "… و{count} أخرى",
    "Ninguna canción de la lista está en tu biblioteca.": (
        "لا توجد أي أغنية من القائمة في مكتبتك."
    ),
    "Estas canciones de la lista no están en tu biblioteca:\n\n{missing}": (
        "هذه الأغاني من القائمة ليست في مكتبتك:\n\n{missing}"
    ),
    # ------------------------------------------------------ vista Canciones
    "Nombre": "الاسم",
    "Duración": "المدة",
    "Artista": "الفنان",
    "Buscar nombre, artista o álbum...": "ابحث عن اسم أو فنان أو ألبوم...",
    "Refrescar canciones": "تحديث الأغاني",
    "Catálogo cargado": "تم تحميل الفهرس",
    "Sin resultados para «{term}»": "لا نتائج لـ «{term}»",
    "Aún no hay favoritas — marca ★ en la vista Canciones": ("لا مفضلة بعد — ضع ★ في عرض الأغاني"),
    "Biblioteca vacía — «Archivo → Escanear biblioteca»": ("المكتبة فارغة — «ملف ← فحص المكتبة»"),
    "{visible} de {total} canciones · {favorites} favoritas": (
        "{visible} من {total} أغنية · {favorites} مفضلة"
    ),
    # ------------------------------------------------------ panel Biblioteca
    "Buscar título, artista o álbum...": "ابحث عن عنوان أو فنان أو ألبوم...",
    "Refrescar biblioteca": "تحديث المكتبة",
    "Biblioteca": "المكتبة",
    "Totales de la biblioteca": "إجماليات المكتبة",
    "(Sin artista)": "(بدون فنان)",
    "(Sin álbum)": "(بدون ألبوم)",
    "(mostrando solo los primeros {limit} resultados)": ("(تُعرض أول {limit} نتيجة فقط)"),
    "{count} pistas": "{count} مقطعاً",
    "{tracks} pistas · {artists} artistas · {albums} álbumes": (
        "{tracks} مقطعاً · {artists} فناناً · {albums} ألبوماً"
    ),
    # -------------------------------------------------------------- Ajustes
    "Ajustes de PyAmp": "إعدادات PyAmp",
    "General": "عام",
    "Idioma:": "اللغة:",
    "Idioma de la aplicación. Al aceptar, PyAmp se reinicia en el idioma elegido.": (
        "لغة التطبيق. عند الموافقة، سيعيد PyAmp التشغيل باللغة المختارة."
    ),
    "Notificaciones": "الإشعارات",
    "Apariencia": "المظهر",
    "Atajos": "الاختصارات",
    "Información": "معلومات",
    "Activar notificaciones de escritorio": "تفعيل إشعارات سطح المكتب",
    "Probar notificación": "اختبار الإشعار",
    "Envía una notificación de prueba ahora": "أرسل إشعاراً تجريبياً الآن",
    "Tema:": "السمة:",
    "Tema visual de toda la aplicación": "السمة المرئية للتطبيق بأكمله",
    "Mostrar espectrograma en la cabecera": "إظهار الطيف في الترويسة",
    "Mostrar imagen en la cabecera": "إظهار الصورة في الترويسة",
    "Pulsa la combinación nueva en cada recuadro. Vacío = valor por defecto.": (
        "اضغط التركيبة الجديدة في كل مربع. فارغ = القيمة الافتراضية."
    ),
    "Ver: Canciones": "عرض: الأغاني",
    "Ver: Favoritos": "عرض: المفضلة",
    "Ver: Radio": "عرض: الراديو",
    "Abrir archivo(s)": "فتح ملف",
    "Guardar playlist": "حفظ قائمة التشغيل",
    "Ajustes": "الإعدادات",
    "Salir": "خروج",
    "Versión:": "الإصدار:",
    "Notificador:": "أداة الإشعارات:",
    "Biblioteca:": "المكتبة:",
    "Idioma": "اللغة",
    # ---------------------------------------------------------------- radio
    "Radio online": "راديو عبر الإنترنت",
    "Radio": "راديو",
    "Emisora": "محطة",
    "Género": "النوع",
    "País": "البلد",
    "Detener": "إيقاف",
    "Añadir": "إضافة",
    "Editar": "تحرير",
    "Eliminar": "إزالة",
    "Buscar emisora, género o país...": "ابحث عن محطة أو نوع أو بلد...",
    "{shown} de {total} emisoras": "{shown} من {total} محطة",
    "Selecciona una emisora": "اختر محطة",
    "No hay emisoras: busca o añade una": "لا توجد محطات: ابحث أو أضف واحدة",
    "Esa emisora ya está en la lista.": "هذه المحطة موجودة بالفعل في القائمة.",
    "Solo se pueden editar tus emisoras": "يمكن تحرير محطاتك فقط",
    "Solo se pueden borrar tus emisoras": "يمكن حذف محطاتك فقط",
    "¿Eliminar «{name}»?": "هل تريد حذف «{name}»؟",
    "Reproduciendo {name}": "جارٍ تشغيل {name}",
    "▶ {name} (radio)": "▶ {name} (راديو)",
    "Radio detenida": "تم إيقاف الراديو",
    "Emisora de radio": "محطة راديو",
    "Nombre:": "الاسم:",
    "Dirección (URL):": "العنوان (URL):",
    "Género:": "النوع:",
    "Clásica": "كلاسيكية",
    "Actualidad": "أخبار",
    "Cultura": "ثقافة",
    "EE. UU.": "الولايات المتحدة",
    "Suiza": "سويسرا",
    "Francia": "فرنسا",
    "España": "إسبانيا",
    "Buscar emisoras": "البحث عن محطات",
    "Busca emisoras online de tu zona": "ابحث عن محطات عبر الإنترنت قريبة منك",
    "Aún no tienes emisoras. Busca las de tu zona.": ("ليس لديك محطات بعد. ابحث عن محطات منطقتك."),
    "Buscando emisoras…": "جارٍ البحث عن محطات…",
    "Usando tu ubicación para buscarlas…": "يُستخدم موقعك للعثور عليها…",
    "Se encontraron {n} emisoras": "تم العثور على {n} محطة",
    "No se pudieron buscar emisoras: {error}": "تعذّر البحث عن المحطات: {error}",
    # ----------------------------------------------------------------- letra
    "Letra — PyAmp": "الكلمات — PyAmp",
    "Letra no disponible :(": "الكلمات غير متاحة :(",
    "No se encontró letra sincronizada en internet": "لم يتم العثور على كلمات متزامنة على الإنترنت",
    "No se pudo conectar con el buscador de letras. Inténtalo de nuevo.": "تعذّر الاتصال بالبحث عن الكلمات. حاول مرة أخرى.",
    "No hay ninguna pista en reproducción": "لا يوجد مقطع قيد التشغيل",
    "No encontré «{stem}.lrc» (junto al audio o en {directory})": (
        "لم أجد «{stem}.lrc» (بجانب الصوت أو في {directory})"
    ),
    "No se pudo leer {name}: {error}": "تعذّرت قراءة {name}: {error}",
    "{name}: sin marcas de tiempo [mm:ss]": "{name}: بدون طوابع زمنية [mm:ss]",
    "Letra: {name}": "الكلمات: {name}",
    # -------------------------------------------------------- editor de letras
    "Editar letra — {title}": "تحرير الكلمات — {title}",
    "Existente": "موجود",
    "Nuevo": "جديد",
    "Formato: una línea por frase. Para sincronizar añade marcas de tiempo "
    "«[mm:ss]» al principio de cada línea.": (
        "التنسيق: سطر واحد لكل عبارة. للمزامنة أضف طوابع زمنية «[mm:ss]» " "في بداية كل سطر."
    ),
    "Escribe aquí la letra de la canción...": "اكتب كلمات الأغنية هنا...",
    "Guardar": "حفظ",
    "No se pudo guardar": "تعذّر الحفظ",
    "No se pudo escribir {path}:\n{error}": "تعذّرت الكتابة في {path}:\n{error}",
    # --------------------------------------------------- carátula / metadatos
    "Carátula": "الغلاف",
    "Artista desconocido": "فنان غير معروف",
    "Sin título": "بدون عنوان",
    # --------------------------------------------------- 0.2.0: ventana/temas
    "Tamaño de la ventana:": "حجم النافذة:",
    "Ancho": "العرض",
    "Alto": "الارتفاع",
    "Tamaño por defecto de la ventana principal": "الحجم الافتراضي للنافذة الرئيسية",
    "Tamaño de ventana: {width}×{height}": "حجم النافذة: {width}×{height}",
    "Crear tema nuevo…": "إنشاء سمة جديدة…",
    "Crear tema nuevo": "إنشاء سمة جديدة",
    "Nombre del tema:": "اسم السمة:",
    "Mi tema": "سمتي",
    "Nombre para el nuevo tema": "اسم للسمة الجديدة",
    "Fondo:": "الخلفية:",
    "Texto:": "النص:",
    "Acento:": "اللون المميز:",
    "Elegir color": "اختر لوناً",
    "Mostrar archivos ocultos": "إظهار الملفات المخفية",
    "Los archivos ocultos aparecen al principio, con un «-» delante.": (
        "تظهر الملفات المخفية في البداية مع «-» قبلها."
    ),
    "Mostrando archivos ocultos": "جارٍ إظهار الملفات المخفية",
    "Ocultando archivos ocultos": "جارٍ إخفاء الملفات المخفية",
    # ------------------------------------------------- 0.2.0: menú canciones
    "Mover a favoritos": "نقل إلى المفضلة",
    "Quitar de favoritos": "إزالة من المفضلة",
    "Ocultar": "إخفاء",
    "Mostrar": "إظهار",
    "Renombrar": "إعادة تسمية",
    "Editar metadata": "تحرير البيانات الوصفية",
    "Pista oculta": "مقطع مخفي",
    "Pista visible": "مقطع ظاهر",
    "Nuevo nombre:": "الاسم الجديد:",
    "Ya existe un archivo con ese nombre": "يوجد ملف بهذا الاسم بالفعل",
    "No se pudo renombrar: {error}": "تعذّرت إعادة التسمية: {error}",
    "Renombrado a {name}": "أُعيدت التسمية إلى {name}",
    "No se encontró el archivo: {path}": "لم يتم العثور على الملف: {path}",
    "¿Quitar «{name}» de la biblioteca?\n(El archivo no se borra del disco.)": (
        "هل تريد إزالة «{name}» من المكتبة؟\n(لن يُحذف الملف من القرص.)"
    ),
    "Pista eliminada de la biblioteca": "تمت إزالة المقطع من المكتبة",
    "No se pudo eliminar: {error}": "تعذّرت الإزالة: {error}",
    "No se pudo guardar la metadata: {error}": "تعذّر حفظ البيانات الوصفية: {error}",
    "Metadata actualizada": "تم تحديث البيانات الوصفية",
    # -------------------------------------------------- 0.2.0: editor metadata
    "Título:": "العنوان:",
    "Artista:": "الفنان:",
    "Álbum:": "الألبوم:",
    "Artista del álbum:": "فنان الألبوم:",
    "Año:": "السنة:",
    "N.º de pista:": "رقم المقطع:",
    "N.º de disco:": "رقم القرص:",
    # ------------------------------------------------------- 0.2.0: radio
    "Editar Valores": "تحرير القيم",
    # ------------------------------------------------ 0.2.1: historial mensual
    "&Historial": "&السجل",
    "Ver historial del mes": "عرض سجل الشهر",
    "Historial — PyAmp": "السجل — PyAmp",
    "Las 10 canciones más escuchadas": "أكثر 10 أغانٍ استماعاً",
    "Aún no está listo :/": "ليس جاهزاً بعد :/",
    "Cerrar": "إغلاق",
    "{rank}. {title} — {artist}  ({count}×)": "{rank}. {title} — {artist}  ({count}×)",
    "Tu historial del mes ya está listo": "سجل الشهر جاهز الآن",
    "Pulsa para ver las 10 canciones más escuchadas del mes pasado.": (
        "اضغط لعرض أكثر 10 أغانٍ استماعاً في الشهر الماضي."
    ),
    "Ver historial": "عرض السجل",
    # ------------------------------------------------ 0.2.2: ajustes/avanzado
    "Avanzado": "متقدم",
    "Proximamente... :)": "قريباً... :)",
    "Restaurar valores de fábrica": "استعادة إعدادات المصنع",
    "Borra la biblioteca de canciones, los favoritos, las listas, las emisoras de radio, los temas personalizados y todos los ajustes, incluido el idioma.\nTus archivos de música no se borran.": (
        "يحذف مكتبة الأغاني والمفضلات وقوائم التشغيل ومحطات الراديو والسمات المخصصة "
        "وجميع الإعدادات، بما فيها اللغة.\nلن تُحذف ملفات الموسيقى."
    ),
    "¿Restaurar PyAmp a sus valores de fábrica?\n\nSe eliminarán la biblioteca de canciones, los favoritos, las listas, las emisoras de radio, los temas personalizados y todos los ajustes, incluido el idioma.\nTus archivos de música no se borran.\n\nLa app se cerrará y recibirás una notificación para abrirla de nuevo.": (
        "هل تريد إعادة ضبط PyAmp إلى إعدادات المصنع؟\n\n"
        "سيتم حذف مكتبة الأغاني والمفضلات وقوائم التشغيل ومحطات الراديو والسمات "
        "المخصصة وجميع الإعدادات، بما فيها اللغة.\n"
        "لن تُحذف ملفات الموسيقى.\n\n"
        "سيُغلق التطبيق وستتلقى إشعاراً لفتحه مرة أخرى."
    ),
    "Eliminar tema": "حذف السمة",
    "Nombre del tema actual": "اسم السمة الحالية",
    "¿Eliminar el tema «{name}»?": "هل تريد حذف السمة «{name}»؟",
    "Solo se pueden renombrar los temas personalizados": ("يمكن إعادة تسمية السمات المخصصة فقط"),
    "Solo se pueden eliminar los temas personalizados": "يمكن حذف السمات المخصصة فقط",
    "Tema eliminado": "تم حذف السمة",
    "Tema renombrado": "تمت إعادة تسمية السمة",
    # ------------------------------------------------ 0.2.1: información/instalar
    "Autor:": "المؤلف:",
    "Sistema:": "النظام:",
    "Python:": "Python:",
    "Qt:": "Qt:",
    "Formato:": "التنسيق:",
    "Código fuente (Python)": "الشيفرة المصدرية (Python)",
    "Ejecutable de Windows (.exe)": "ملف تنفيذي لويندوز (.exe)",
    "Aplicación de macOS (.app)": "تطبيق macOS (.app)",
    "AppImage de Linux": "AppImage لينكس",
    "Instalar": "تثبيت",
    "Instala PyAmp en este equipo": "ثبّت PyAmp على هذا الجهاز",
    "Instalando PyAmp": "جارٍ تثبيت PyAmp",
    "Instalación de PyAmp": "تثبيت PyAmp",
    "Instalando PyAmp…": "جارٍ تثبيت PyAmp…",
    "Preparando la instalación…": "جارٍ تحضير التثبيت…",
    "Copiando archivos…": "جارٍ نسخ الملفات…",
    "Copiando la aplicación…": "جارٍ نسخ التطبيق…",
    "Creando el acceso directo…": "جارٍ إنشاء الاختصار…",
    "Actualizando el menú de aplicaciones…": "جارٍ تحديث قائمة التطبيقات…",
    "Instalación completada.": "اكتمل التثبيت.",
    "PyAmp se ha instalado correctamente.": "تم تثبيت PyAmp بنجاح.",
    "Instalación completada": "اكتمل التثبيت",
    "¿Quieres eliminar el archivo instalador?\n{path}": ("هل تريد حذف ملف التثبيت؟\n{path}"),
    "Archivo instalador eliminado.": "تم حذف ملف التثبيت.",
    "No se pudo eliminar el archivo instalador.": "تعذّر حذف ملف التثبيت.",
    "No se pudo instalar: {error}": "تعذّر التثبيت: {error}",
    "No se encontró la carpeta de aplicaciones.": "لم يتم العثور على مجلد التطبيقات.",
    "La instalación automática solo está disponible en la app empaquetada.": (
        "التثبيت التلقائي متاح فقط في التطبيق المعبّأ."
    ),
    "Sistema operativo no compatible.": "نظام التشغيل غير مدعوم.",
    "Desinstalar PyAmp": "إلغاء تثبيت PyAmp",
    "Desinstala PyAmp y sus datos de este equipo": ("أزل تثبيت PyAmp وبياناته من هذا الجهاز"),
    "¿Desinstalar PyAmp de este equipo?\n\nSe eliminarán la aplicación instalada, la configuración, la biblioteca, las carátulas, las letras, las descargas guardadas por PyAmp y el runtime.\nTus archivos de música no se borran.\n\nPyAmp se cerrará para completar la desinstalación.": (
        "هل تريد إزالة تثبيت PyAmp من هذا الجهاز؟\n\nسيتم حذف التطبيق المثبّت "
        "والإعدادات والمكتبة والصور والأغاني النصية والملفات التي نزّلها PyAmp "
        "والبيئة التشغيلية.\nلن يتم حذف ملفات الموسيقى.\n\nسيُغلق PyAmp لإكمال إزالة التثبيت."
    ),
    "Desinstalando PyAmp al cerrar…": "جارٍ إزالة تثبيت PyAmp عند الإغلاق…",
    "PyAmp se desinstalará al cerrar la aplicación.": ("ستتم إزالة تثبيت PyAmp عند إغلاق التطبيق."),
    "No se pudo preparar la desinstalación: {error}": ("تعذّر تجهيز إزالة التثبيت: {error}"),
    "PyAmp se ha desinstalado. Se eliminaron {count} archivos o carpetas.": (
        "تمت إزالة تثبيت PyAmp. تم حذف {count} ملفًا أو مجلدًا."
    ),
    "No se pudo eliminar todo: {items}": "تعذّر حذف كل شيء: {items}",
    "No se encontró ninguna instalación de PyAmp que eliminar.": (
        "لم يتم العثور على تثبيت لـ PyAmp لإزالته."
    ),
    # ------------------------------------------- 0.2.3: radio/búsquedas/historial
    "Buscar en internet la canción que suena en la radio": (
        "ابحث في الإنترنت عن الأغنية التي تُبث على الراديو"
    ),
    "Buscar canción de la radio": "ابحث عن أغنية الراديو",
    "Esta función solo está disponible mientras suena la radio": (
        "هذه الميزة متاحة فقط أثناء تشغيل الراديو"
    ),
    "La emisora no está informando del nombre de la canción": ("المحطة لا تُرسل اسم الأغنية"),
    "Sin información de la canción": "لا توجد معلومات عن الأغنية",
    "Esta emisora no envía el nombre de la canción que está sonando.": (
        "هذه المحطة لا ترسل اسم الأغنية التي تُبث حالياً."
    ),
    "Buscando «{term}» en internet…": "جارٍ البحث عن «{term}» في الإنترنت…",
    "Identificando la canción de la radio…": "جارٍ التعرّف على أغنية الراديو…",
    "Canción encontrada": "تم العثور على الأغنية",
    "Canción encontrada: {name} — {artist}": "تم العثور على الأغنية: {name} — {artist}",
    "Nombre: {name}\nArtista: {artist}\nDuración: {duration}\nEnlace: {link}": (
        "الاسم: {name}\nالفنان: {artist}\nالمدة: {duration}\nالرابط: {link}"
    ),
    "No se pudo buscar la canción: {error}": "تعذّر البحث عن الأغنية: {error}",
    "No se encontró la canción en internet": "لم يتم العثور على الأغنية في الإنترنت",
    "Búsqueda de canción": "البحث عن أغنية",
    "Descargando «{name}» en {folder}…": "جارٍ تنزيل «{name}» إلى {folder}…",
    "Canción descargada": "تم تنزيل الأغنية",
    "Canción descargada: {path}": "تم تنزيل الأغنية: {path}",
    "Falta yt-dlp: instálalo para descargar canciones automáticamente.": (
        "yt-dlp غير مثبّت: ثبّته لتنزيل الأغاني تلقائياً."
    ),
    "No se pudo descargar la canción: {error}": "تعذّر تنزيل الأغنية: {error}",
    "No se encontró el archivo descargado": "لم يتم العثور على الملف الذي تم تنزيله",
    "Descarga fallida": "فشل التنزيل",
    "Abrir PyAmp": "فتح PyAmp",
    "Más escuchadas": "الأكثر استماعاً",
    "Búsquedas": "عمليات البحث",
    "Canciones buscadas:": "الأغاني التي تم البحث عنها:",
    "Todavía no hay canciones buscadas.": "لا توجد أغانٍ تم البحث عنها بعد.",
    "Artista: {artist}": "الفنان: {artist}",
    "Duración: {duration}": "المدة: {duration}",
    "Enlace: {link}": "الرابط: {link}",
    "Enlace: —": "الرابط: —",
    "Eliminar esta búsqueda": "حذف هذا البحث",
    "Descargar esta canción": "تنزيل هذه الأغنية",
    "Búsqueda eliminada": "تم حذف البحث",
    "La búsqueda ya no existía": "البحث لم يعد موجوداً",
    "No se pudo eliminar la búsqueda: {error}": "تعذّر حذف البحث: {error}",
    "2 zonas (actual)": "منطقتان (الحالي)",
    "1 zona": "منطقة واحدة",
    "Forma del espectrograma: dos zonas o una sola": ("شكل الطيف: منطقتان أو منطقة واحدة"),
    "Tipo de espectrograma:": "نوع الطيف:",
    "¿Quieres eliminar el archivo «{name}»?": "هل تريد حذف الملف «{name}»؟",
    "No se pudo eliminar el archivo: {error}": "تعذّر حذف الملف: {error}",
    "Archivo de lista eliminado: {name}": "تم حذف ملف قائمة التشغيل: {name}",
    # -------------------------------------- 0.2.6: التنزيلات والتحديثات
    "Descargar canciones": "تنزيل الأغاني",
    "Pega un enlace de YouTube (o de otra web) para esa canción, o escribe un título para buscar. Después puedes escucharla antes de descargarla.": (
        "الصق رابط YouTube (أو موقع آخر) لأغنية معيّنة، أو اكتب عنواناً للبحث. "
        "يمكنك الاستماع إليها قبل تنزيلها."
    ),
    "https://youtube.com/watch?v=...  o  «nombre de la canción»": (
        "https://youtube.com/watch?v=...  أو  «عنوان الأغنية»"
    ),
    "Buscar": "بحث",
    "Escribe algo para buscar.": "اكتب شيئاً للبحث.",
    "Escuchar": "استماع",
    "Descargar": "تنزيل",
    "Reproduce la canción elegida antes de descargarla": "شغّل الأغنية المختارة قبل تنزيلها",
    "Guarda la canción en tu equipo": "احفظ الأغنية على جهازك",
    "Escribe un enlace o un título para buscar.": "اكتب رابطاً أو عنواناً للبحث.",
    "Buscando {kind}…": "جارٍ البحث عن {kind}…",
    "enlace": "رابط",
    "búsqueda": "بحث",
    "{count} resultado(s). Elige uno para escucharlo o descargarlo.": (
        "{count} نتيجة. اختر واحدة للاستماع إليها أو تنزيلها."
    ),
    "No se encontraron canciones para esa búsqueda.": "لم يتم العثور على أغانٍ لهذا البحث.",
    "No se pudo buscar: {error}": "تعذّر البحث: {error}",
    "Preparando la escucha…": "جارٍ تجهيز التشغيل…",
    "Reproduciendo vista previa: {title}": "جارٍ تشغيل المعاينة: {title}",
    "No se pudo reproducir: {error}": "تعذّر التشغيل: {error}",
    "(sin artista)": "(بدون فنان)",
    "Descargar canción": "تنزيل أغنية",
    "Guardar en:": "الحفظ في:",
    "Examinar…": "استعراض…",
    "Elige el formato del archivo que se guardará en tu equipo.": "اختر صيغة الملف الذي سيُحفظ على جهازك.",
    "M4A (mejor calidad, sin recodificar)": "M4A (أفضل جودة، بدون إعادة ترميز)",
    "MP3 (recodificado, necesita FFmpeg)": "MP3 (مع إعادة ترميز، يحتاج FFmpeg)",
    "Mejor disponible (formato original)": "الأفضل المتاح (الصيغة الأصلية)",
    "FFmpeg no encontrado": "لم يتم العثور على FFmpeg",
    "Para guardar en MP3 necesitas FFmpeg en el sistema. Elige M4A o instala FFmpeg.": (
        "لحفظ الملف بصيغة MP3 تحتاج إلى FFmpeg في النظام. اختر M4A أو ثبّت FFmpeg."
    ),
    "Editar letra": "تحرير الكلمات",
    "Reproduce una canción para editar su letra": "شغّل أغنية لتحرير كلماتها",
    "Reproduce una canción para editar su metadata": "شغّل أغنية لتحرير بياناتها الوصفية",
    "Editar o escribir la letra de la canción actual": "تحرير أو كتابة كلمات الأغنية الحالية",
    "Editar los datos de la canción actual (título, artista, álbum…)": (
        "تحرير بيانات الأغنية الحالية (العنوان، الفنان، الألبوم…)"
    ),
    "Buscar actuali&zaciones...": "البحث عن &تحديثات...",
    "Comprueba en GitHub si hay una versión nueva de PyAmp": (
        "تحقق من GitHub إذا كانت هناك نسخة جديدة من PyAmp"
    ),
    "Buscando actualizaciones…": "جارٍ البحث عن تحديثات…",
    "Estás al día: PyAmp {version} es la última versión.": (
        "أنت محدَّث: PyAmp {version} هي أحدث نسخة."
    ),
    "No se pudo comprobar si hay actualizaciones: {error}": ("تعذّر التحقق من التحديثات: {error}"),
    "Eliminar todas las búsquedas": "حذف كل عمليات البحث",
    "Borra todo el historial de búsquedas": "حذف كل سجل البحث",
    "¿Seguro que quieres eliminar todas las búsquedas guardadas?": (
        "هل تريد بالتأكيد حذف كل عمليات البحث المحفوظة؟"
    ),
    "No se pudieron eliminar las búsquedas: {error}": "تعذّر حذف عمليات البحث: {error}",
    "{count} búsquedas eliminadas": "تم حذف {count} عملية بحث",
    "Añadida a la biblioteca: {path}": "أُضيفت إلى المكتبة: {path}",
    "Descarga completada: {path}": "اكتمل التنزيل: {path}",
    "Descargada, pero no se pudo añadir a la biblioteca: {error}": (
        "تم تنزيلها، لكن تعذّر إضافتها إلى المكتبة: {error}"
    ),
    "▶ Escuchando vista previa: {name}": "▶ جارٍ تشغيل المعاينة: {name}",
    "Nueva versión disponible: {version}": "نسخة جديدة متاحة: {version}",
    "Hay una nueva versión de PyAmp: {version}": "هناك نسخة جديدة من PyAmp: {version}",
    "Descargar e instalar": "تنزيل وتثبيت",
    "Abrir la página en el navegador": "فتح الصفحة في المتصفح",
    "Se ha descargado:\n\n{path}\n\n¿Cerrar PyAmp y abrir la nueva versión ahora?": (
        "تم التنزيل:\n\n{path}\n\nهل تريد إغلاق PyAmp وفتح النسخة الجديدة الآن؟"
    ),
    "No se pudo descargar": "تعذّر التنزيل",
    "La descarga falló: {error}": "فشل التنزيل: {error}",
    "Esta versión no incluye notas de cambios.": "لا تتضمن هذه النسخة ملاحظات الإصدار.",
    "⏸ Pausar": "⏸ إيقاف مؤقت",
    "▶ Reproducir": "▶ تشغيل",
    "Activo por defecto: los .zip se preparan al salir de PyAmp.": "مفعّل افتراضيًا: تُجهَّز ملفات .zip عند الخروج من PyAmp.",
    "Actualizar": "تحديث",
    "Aleatorio (multimedia)": "عشوائي (وسائط)",
    "Anterior (multimedia)": "السابق (وسائط)",
    "Audio": "الصوت",
    "Automática (Bluetooth si está conectado)": "تلقائي (بلوتوث إذا كان متصلاً)",
    "Avanzar 10 segundos": "تقديم 10 ثوانٍ",
    "Avanzar (multimedia)": "تقديم سريع (وسائط)",
    "Bajar volumen": "خفض الصوت",
    "Bajar volumen (multimedia)": "خفض الصوت (وسائط)",
    "Borra de golpe los tres datos principales de PyAmp.": "يحذف دفعة واحدة البيانات الثلاث الرئيسية في PyAmp.",
    "Botón anterior": "زر السابق",
    "Botón detener": "زر الإيقاف",
    "Botón pausar": "زر الإيقاف المؤقت",
    "Botón reproducir": "زر التشغيل",
    "Botón reproducir/pausar": "زر التشغيل/الإيقاف المؤقت",
    "Botón siguiente": "زر التالي",
    "Botones multimedia actualizados": "تم تحديث أزرار الوسائط",
    "Botones multimedia y Bluetooth": "أزرار الوسائط والبلوتوث",
    "Buscando letra…": "جارٍ البحث عن كلمات الأغنية…",
    "Buscando letra en internet…": "جارٍ البحث عن كلمات الأغنية على الإنترنت…",
    "Buscar de nuevo altavoces y auriculares conectados": "البحث مرة أخرى عن السماعات والسماعات المتصلة",
    "Buscar letra en internet": "البحث عن كلمات الأغنية على الإنترنت",
    "Buscar letra manualmente": "البحث عن كلمات الأغنية يدويًا",
    "Buscar letra manualmente…": "البحث عن كلمات الأغنية يدويًا…",
    "Búsqueda de canciones": "بحث الأغاني",
    "Búsquedas guardadas": "عمليات البحث المحفوظة",
    "Canciones (biblioteca)": "الأغاني (المكتبة)",
    "Carátulas descargadas": "الأغلفة المُنزَّلة",
    "Carátulas y letras: {size}": "الأغلفة والكلمات: {size}",
    "Comprimiendo…": "جارٍ الضغط…",
    "Comprimir ahora": "اضغط الآن",
    "Descarga completada": "تم إكمال التنزيل",
    "Descarga eliminada": "تم حذف التنزيل",
    "Descargando {name}… {percent}%": "جارٍ تنزيل {name}… {percent}%",
    "Descargas": "التنزيلات",
    "Descargas de canciones realizadas": "تنزيلات الأغاني",
    "Descargas realizadas:": "التنزيلات المنجزة:",
    "Detener (multimedia)": "إيقاف (وسائط)",
    "Editar &metadata...": "تحرير &البيانات الوصفية...",
    "Eliminado — ": "تم الحذف — ",
    "Eliminar datos": "حذف البيانات",
    "Eliminar esta descarga del historial": "إزالة هذا التنزيل من السجل",
    "¿Eliminar {items}?\n\nEsta acción no se puede deshacer.": "هل تريد حذف {items}؟\n\nلا يمكن التراجع عن هذا الإجراء.",
    "¿Eliminar las emisoras de radio, los favoritos y las canciones de la biblioteca?\n\nEsta acción no se puede deshacer.": "هل تريد حذف محطات الراديو والمفضلة والأغاني من المكتبة؟\n\nلا يمكن التراجع عن هذا الإجراء.",
    "Eliminar lo seleccionado": "حذف المحدد",
    "Eliminar radio, favoritos y canciones": "حذف الراديو والمفضلة والأغاني",
    "Emisoras de radio": "محطات الراديو",
    "Espera a que termine la búsqueda actual…": "انتظر انتهاء البحث الحالي…",
    "Estará listo en {countdown}": "سيكون جاهزًا خلال {countdown}",
    "Favoritos": "المفضلة",
    "Fecha: {date}": "التاريخ: {date}",
    "Guardar en": "الحفظ في",
    "Historial de descargas": "سجل التنزيلات",
    "Historial de escuchadas": "سجل الاستماع",
    "Introduce solo el nombre y el artista": "أدخل الاسم والفنان فقط",
    "La descarga ya no existía": "لم يعد التنزيل موجودًا",
    "La letra está vacía": "الكلمات فارغة",
    "Letra encontrada en internet": "تم العثور على الكلمات على الإنترنت",
    "Letras guardadas": "الكلمات المحفوظة",
    "Liberados {size}": "تم تحرير {size}",
    "Lista de reproducción": "قائمة التشغيل",
    "Listas guardadas (.m3u)": "قوائم التشغيل المحفوظة (.m3u)",
    "Marca al menos una casilla para borrar algo.": "حدد مربعًا واحدًا على الأقل لحذف شيء ما.",
    "Marca lo que quieras borrar y pulsa el botón. Tus archivos de música no se borran.": "حدد ما تريد حذفه واضغط الزر. لن تُحذف ملفات الموسيقى الخاصة بك.",
    "Marcada a {time}": "عُلّمت في {time}",
    "No disponible: {name}": "غير متوفر: {name}",
    "No había datos que borrar": "لا توجد بيانات لحذفها",
    "No había nada que hacer": "لا شيء كان يجب فعله",
    "No hay nada grande que comprimir todavía.": "لا يوجد شيء كبير للضغط بعد.",
    "No se pudo completar el borrado: {error}": "تعذّر إكمال الحذف: {error}",
    "No se pudo eliminar la descarga: {error}": "تعذّر حذف التنزيل: {error}",
    "No se pudo reproducir {title}": "تعذّر تشغيل {title}",
    "Nombre de la canción": "اسم الأغنية",
    "Origen: {source}": "المصدر: {source}",
    "País:": "الدولة:",
    "Panel de descargas": "لوحة التنزيلات",
    "Para lo que suene y reproduce esta canción": "يوقف ما يُشغَّل ويشغّل هذه الأغنية",
    "Pulsa el botón del dispositivo o la combinación que quieras usar.": "اضغط زر الجهاز أو التوليفة التي تريد استخدامها.",
    "Pulsa para marcar el momento de esta línea": "اضغط لتعليم وقت هذا السطر",
    "Pulsa Reproducir y vuelve a pulsar la línea cuando suene": "اضغط تشغيل ثم اضغط السطر مرة أخرى عندما يُغنَى",
    "Pulsa una línea mientras suena la canción para marcar su momento": "اضغط على سطر أثناء تشغيل الأغنية لتعليم وقته",
    "PyAmp acepta los botones multimedia habituales de auriculares y dispositivos Bluetooth (reproducir, pausar, siguiente, volumen, etc.). Aquí puedes cambiar qué hace cada botón o asignarle una combinación de teclas. Deja una casilla vacía para desactivar ese botón. La asignación se aplica a todos los dispositivos.": "يقبل PyAmp أزرار الوسائط المعتادة من السماعات وأجهزة البلوتوث (تشغيل، إيقاف مؤقت، التالي، الصوت، إلخ). هنا يمكنك تغيير وظيفة كل زر أو إسناد توليفة مفاتيح له. اترك المربع فارغًا لتعطيل ذلك الزر. يسري الإسناد على جميع الأجهزة.",
    "Radio reconectada: {name}": "أُعيد الاتصال بالراديو: {name}",
    "Reconectando {name}…": "جارٍ إعادة الاتصال بـ{name}…",
    "Reductor de espacio en disco": "وفّر مساحة القرص",
    "Repetir (multimedia)": "تكرار (وسائط)",
    "Reproducir/Pausar": "تشغيل/إيقاف مؤقت",
    "Restaurados {count} archivos": "تمت استعادة {count} ملفات",
    "Restaurando…": "جارٍ الاستعادة…",
    "Restaurar archivos comprimidos": "استعادة الملفات المضغوطة",
    "Restaurar botones multimedia": "إعادة ضبط أزرار الوسائط",
    "Retroceder 10 segundos": "ترجيع 10 ثوانٍ",
    "Retroceder (multimedia)": "ترجيع (وسائط)",
    "Salida de audio:": "مخرج الصوت:",
    "Salida de audio actualizada": "تم تحديث مخرج الصوت",
    "Salida donde suena PyAmp. En automático se usan los cascos Bluetooth si están conectados; si no, la salida del sistema.": "المكان الذي يخرج منه صوت PyAmp. في الوضع «تلقائي» تُستخدم سماعات البلوتوث إذا كانت متصلة، وإلا يُستخدم مخرج النظام.",
    "Selecciona una emisora para reproducirla": "اختر محطة لتشغيلها",
    "Siguiente (multimedia)": "التالي (وسائط)",
    "Silenciar (multimedia)": "كتم (وسائط)",
    "Subir volumen": "رفع الصوت",
    "Subir volumen (multimedia)": "رفع الصوت (وسائط)",
    "Todavía no hay descargas.": "لا توجد تنزيلات بعد.",
    "Ver búsquedas": "عرض عمليات البحث",
    "Ver descargas": "عرض التنزيلات",
    "Ver: Descargar canciones": "عرض: تنزيل الأغاني",
    "Ya comprimido: {names}": "مُضغوط بالفعل: {names}",
    "Ya está listo :D": "أصبح جاهزًا :D",
    "Comprime en .zip las cachés de desarrollo y los datos de PyAmp que solo hacen falta mientras suena (carátulas y letras): al abrir la app lo necesario se descomprime y, al cerrar, se vuelve a comprimir. Las carpetas build y dist no se comprimen (son binarios ya comprimidos): se pueden eliminar porque se regeneran al compilar.": "يضغط ذاخر التطوير وبيانات PyAmp التي لا تُطلب إلا أثناء التشغيل (الأغلفة والكلمات) في ملفات .zip: عند فتح التطبيق يُفكّ ضغط ما يلزم، وعند إغلاقه يُعاد ضغطه. لا تُضغط مجلدات build وdist (إنها ملفات ثنائية مضغوطة أصلًا): يمكنك حذفها لأنها تُعاد بناءها عند تجميع PyAmp.",
    "Cachés de desarrollo: {names} ({size})": "ذاخر التطوير: {names} ({size})",
    "Compilación: {names} ({size}) — se pueden eliminar": "البناء: {names} ({size}) — يمكن حذفها",
    "Eliminar build y dist": "حذف build وdist",
    "Se regeneran la próxima vez que compiles PyAmp.": "تُعاد إنشاؤها في المرة القادمة التي تبني فيها PyAmp.",
    "¿Eliminar las carpetas build y dist?\n\nSe regeneran al compilar PyAmp. Ahorrarás {size}.": "هل تريد حذف مجلدَي build وdist؟\n\nتُعاد بناؤهما عند تجميع PyAmp. ستوفّر {size}.",
    "Eliminando…": "جارٍ الحذف…",
    "No hay carpetas de compilación": "لا توجد مجلدات بناء",
    "A&yuda": "&مساعدة",
    "Guía de inicio": "دليل البدء",
    "Empezar a usar PyAmp": "ابدأ استخدام PyAmp",
}

#: Traducciones por código de idioma.
_TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": _EN,
    "it": _IT,
    "ar": _AR,
}


def detect_system_language() -> str:
    """Idioma del dispositivo, o el más cercano de los disponibles."""
    try:
        from PySide6.QtCore import QLocale

        locale = QLocale.system()
        candidates = list(locale.uiLanguages()) or [locale.name()]
    except Exception:  # noqa: BLE001 - sin Qt todavía: se usa el idioma base
        candidates = []
    aliases = {
        "es": "es",
        "en": "en",
        "it": "it",
        "ar": "ar",
        "pt": "es",
        "ca": "es",
        "gl": "es",
    }
    for candidate in candidates:
        code = str(candidate).replace("_", "-").split("-", 1)[0].strip().lower()
        if code in aliases:
            return aliases[code]
    return DEFAULT_LANGUAGE


def set_language(code: str) -> str:
    global _LANGUAGE
    key = str(code).strip().lower()
    _LANGUAGE = key if key in LANGUAGES else DEFAULT_LANGUAGE
    return _LANGUAGE


def current_language() -> str:
    return _LANGUAGE


def language_name(code: str) -> str:
    return LANGUAGES.get(str(code).strip().lower(), LANGUAGES[DEFAULT_LANGUAGE])


def is_rtl(code: str | None = None) -> bool:
    # El árabe (y otros idiomas RTL) se escriben de derecha a izquierda.
    key = str(code or _LANGUAGE).strip().lower()
    return key in RTL_LANGUAGES


def tr(text: str) -> str:
    if _LANGUAGE == DEFAULT_LANGUAGE:
        return text
    return _TRANSLATIONS.get(_LANGUAGE, {}).get(text, text)
