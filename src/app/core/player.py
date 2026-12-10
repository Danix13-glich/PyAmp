from __future__ import annotations

import contextlib
import logging
import random
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from app.audio.base_backend import AudioBackend, BackendError
from app.audio.vlc_backend import VlcBackend
from app.library.metadata import MetadataError, extract_cover, read_metadata
from app.library.models import Track

from .playlist import PlaylistModel
from .settings import Settings, get_settings
from .signals import app_signals

logger = logging.getLogger(__name__)

STATE_PLAYING = "playing"
STATE_PAUSED = "paused"
STATE_STOPPED = "stopped"

#: Si el cursor está más allá de este umbral, "anterior" reinicia la pista
#: (comportamiento clásico de Winamp).
PREV_RESTART_THRESHOLD_MS = 3000
POLL_INTERVAL_MS = 250
#: Pequeña espera tras "fin de pista" antes de avanzar (VLC termina su
#: limpieza interna en su propio hilo).
AUTO_ADVANCE_DELAY_MS = 100
#: Una radio que deja de estar en estado "Playing" durante este tiempo se
#: vuelve a cargar automáticamente (cortes de red, buffering eterno...).
STREAM_STALL_TICKS = 40
#: Si el reloj del directo deja de avanzar este tiempo, aunque VLC siga
#: diciendo "Playing", también se reconecta (audio congelado por la red).
STREAM_POSITION_STALL_S = 12.0
#: Espera mínima entre reconexiones para no saturar la emisora.
STREAM_RECONNECT_COOLDOWN_S = 5.0
#: El vigía de radio corre en su propio hilo: sigue trabajando aunque la
#: ventana esté minimizada o la interfaz no procese eventos.
STREAM_WATCHDOG_INTERVAL_S = 2.0
#: Segundos sin latido del hilo de UI antes de forzar un reavivie del sondeo.
STREAM_WATCHDOG_UI_STALL_S = 8.0

#: Margen para que VLC tenga la pista cargada antes de aplicar la posición
#: guardada al reabrir la app. Un seek demasiado pronto cae en otra posición.
RESUME_SEEK_DELAY_MS = 900
#: Tras saltar, se comprueba que VLC quedó cerca del punto pedido.
RESUME_VERIFY_DELAY_MS = 500
RESUME_POSITION_TOLERANCE_MS = 2000
RESUME_MAX_ATTEMPTS = 3
#: Un salto manual desde la letra o la barra debe seguir avanzando. libVLC 3
#: puede quedarse detenido justo en el punto pedido; se comprueba y se repite.
SEEK_VERIFY_DELAY_MS = 900
SEEK_VERIFY_TOLERANCE_MS = 150
SEEK_MAX_ATTEMPTS = 2
#: Velocidades disponibles en el botón de velocidad (música y favoritos).
PLAYBACK_SPEEDS = (1.0, 1.5, 2.0)

_MERGED_FIELDS = (
    "title",
    "artist",
    "album",
    "albumartist",
    "genre",
    "year",
    "track_no",
    "disc_no",
    "bitrate",
    "samplerate",
    "channels",
    "codec",
)


class Player(QObject):

    track_changed = Signal(object)
    playback_state_changed = Signal(str)
    position_changed = Signal(int)
    duration_changed = Signal(int)
    volume_changed = Signal(int)
    error_occurred = Signal(str)
    #: Bloque mono float32 para el espectro (sale del hilo de libVLC).
    spectrum_samples = Signal(object)
    #: El repetir se consumió (la pista actual se repitió una vez y se apagó).
    repeat_consumed = Signal()
    #: Se está reconectando una emisora de radio (nombre de la emisora).
    stream_reconnecting = Signal(str)
    #: La emisora volvió a sonar tras una reconexión.
    stream_reconnected = Signal(str)

    # Señales internas: marshaling desde el hilo de VLC al hilo de UI.
    _backend_finished = Signal()
    _backend_error = Signal(str)
    # Señales internas del vigía de radio (hilo propio → hilo de UI).
    _watchdog_reconnect = Signal()
    _watchdog_repair = Signal()

    def __init__(
        self,
        backend: AudioBackend | None = None,
        playlist: PlaylistModel | None = None,
        settings: Settings | None = None,
    ) -> None:
        super().__init__()
        self._settings = settings if settings is not None else get_settings()
        self._playlist = playlist if playlist is not None else PlaylistModel()
        self._state = STATE_STOPPED
        self._duration = 0
        self._shuffle = bool(self._settings.shuffle)
        self._repeat = bool(self._settings.repeat)
        self._speed = PLAYBACK_SPEEDS[0]
        #: Pista sintética de la emisora en curso (None si suena un archivo).
        self._stream_track: Track | None = None
        #: Posición pendiente de aplicar cuando suene una pista concreta.
        self._resume_position_ms = 0
        self._resume_path: str | None = None
        self._resume_attempts = 0
        self._seek_target_ms: int | None = None
        self._seek_attempts = 0
        self._audio_route_ticks = 0
        self._stream_stall_ticks = 0
        self._stream_last_reconnect = 0.0
        self._stream_reconnect_attempts = 0
        self._stream_last_position = 0
        self._stream_position_updated = 0.0
        #: Vigía en hilo propio: el directo se supervisa aunque la ventana
        #: esté en segundo plano y la interfaz no procese eventos.
        self._watchdog_ui_beat = time.monotonic()
        self._watchdog_stop = threading.Event()
        self._watchdog_thread: threading.Thread | None = None
        self._watchdog_reconnect_pending = False
        self._watchdog_repair_pending = False
        #: Modo edición de letra: al terminar la pista no se avanza a la
        #: siguiente; queda en pausa esperando al usuario.
        self.hold_at_end = False
        self._held_at_end = False

        # NB: `_audio_error_msg` NO se llama `_backend_error` para no pisar
        # la señal Qt `_backend_error`.
        self._backend: AudioBackend | None
        self._audio_error_msg: str | None
        if backend is not None:
            self._backend = backend
            self._audio_error_msg = None
        else:
            try:
                self._backend = VlcBackend()
                self._audio_error_msg = None
            except BackendError as exc:
                self._backend = None
                self._audio_error_msg = str(exc)
                logger.error("Audio no disponible: %s", exc)

        if self._backend is not None:
            self._backend.on_finished = self._on_backend_finished
            self._backend.on_error = self._on_backend_error
            try:
                self._backend.set_spectrum_sink(self.spectrum_samples.emit)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Sin análisis de espectro: %s", exc)
            try:
                self._backend.set_audio_device(self._settings.audio_device)
            except Exception as exc:  # noqa: BLE001
                logger.debug("No se pudo aplicar la salida de audio: %s", exc)
            try:
                self._backend.set_volume(self._settings.volume)
                if self._settings.muted:
                    self._backend.set_muted(True)
            except Exception as exc:  # noqa: BLE001
                logger.warning("No se pudo aplicar volumen inicial: %s", exc)

        # El fin de pista llega del hilo de VLC: aquí solo emitimos y, desde
        # el hilo de UI, avanzamos con una espera mínima (nunca VLC en vivo).
        self._backend_finished.connect(self._schedule_auto_advance)
        self._backend_error.connect(self._handle_backend_error)
        # El vigía corre en su propio hilo: sus peticiones vuelven encoladas
        # al hilo de UI (la radio en segundo plano no depende del bucle de
        # eventos de la ventana).
        self._watchdog_reconnect.connect(self._reconnect_stream)
        self._watchdog_repair.connect(self._repair_stream_polling)

        # Reenvío al bus global (señal obligatoria del proyecto).
        self.track_changed.connect(app_signals.track_changed)

        self._timer = QTimer(self)
        self._timer.setInterval(POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._poll)

    # ------------------------------------------------------------- propiedades
    @property
    def playlist(self) -> PlaylistModel:
        return self._playlist

    @property
    def state(self) -> str:
        return self._state

    @property
    def current_track(self) -> Track | None:
        if self._stream_track is not None:
            return self._stream_track
        return self._playlist.current()

    @property
    def is_stream(self) -> bool:
        return self._stream_track is not None

    @property
    def is_available(self) -> bool:
        return self._backend is not None

    @property
    def backend_error(self) -> str | None:
        return self._audio_error_msg

    # ------------------------------------------------------- aleatorio/repetir
    @property
    def shuffle(self) -> bool:
        return self._shuffle

    @shuffle.setter
    def shuffle(self, value: bool) -> None:
        self._shuffle = bool(value)
        self._settings.shuffle = self._shuffle

    @property
    def repeat(self) -> bool:
        return self._repeat

    @repeat.setter
    def repeat(self, value: bool) -> None:
        self._repeat = bool(value)
        self._settings.repeat = self._repeat

    @property
    def speed(self) -> float:
        return self._speed

    def set_speed(self, speed: float) -> float:
        value = min(PLAYBACK_SPEEDS, key=lambda option: abs(option - float(speed)))
        self._speed = value
        if self._backend is not None and not self.is_stream:
            self._backend.set_rate(value)
        return value

    def cycle_speed(self) -> float:
        index = PLAYBACK_SPEEDS.index(self._speed)
        return self.set_speed(PLAYBACK_SPEEDS[(index + 1) % len(PLAYBACK_SPEEDS)])

    # ------------------------------------------------------------ de reproducción
    def add_paths(self, paths: list[str]) -> list[Track]:
        tracks = [Track(path=str(Path(p))) for p in paths if p]
        if tracks:
            self._playlist.add_many(tracks)
        return tracks

    def replace_playlist(self, tracks: list[Track], start_index: int = 0) -> bool:
        if not tracks:
            self.error_occurred.emit("replace_playlist: la lista está vacía")
            return False
        index = max(0, min(start_index, len(tracks) - 1))
        self._playlist.clear()
        self._playlist.add_many(tracks)
        return self.play_index(index)

    def play_stream(self, url: str, title: str = "", artist: str = "") -> bool:
        backend = self._backend
        if backend is None:
            self._emit_unavailable()
            return False
        track = Track(path=str(url), title=title or str(url), artist=artist or None)
        try:
            backend.load(str(url))
            backend.play()
            # La radio siempre suena a velocidad normal; la preferencia de
            # velocidad se conserva para la siguiente canción.
            backend.set_rate(1.0)
        except BackendError as exc:
            logger.error("No se pudo reproducir el flujo %s: %s", url, exc)
            self.error_occurred.emit(str(exc))
            return False
        # La emisora pasa a ser la pista actual: así MPRIS, notificaciones y
        # la cabecera muestran el nombre de la radio, no la última canción.
        self._stream_track = track
        self._stream_stall_ticks = 0
        self._stream_last_reconnect = 0.0
        self._stream_reconnect_attempts = 0
        self._stream_last_position = 0
        self._stream_position_updated = time.monotonic()
        self.clear_resume_position()
        self.clear_seek_verification()
        self._duration = 0
        self._set_state(STATE_PLAYING)
        self._timer.start()
        self._watchdog_ui_beat = time.monotonic()
        self._start_watchdog()
        self.duration_changed.emit(0)
        self.track_changed.emit(track)
        self.playback_state_changed.emit(STATE_PLAYING)
        return True

    def load_playlist(self, path: str | Path) -> int:
        count = self._playlist.load_m3u(path)
        if count:
            self._select_without_playing(0)
        return count

    def save_playlist(self, path: str | Path) -> None:
        self._playlist.save_m3u(path)

    def play(self) -> None:
        if self._backend is None:
            self._emit_unavailable()
            return
        if self._state == STATE_PAUSED:
            if self._held_at_end:
                # Terminó retenida (editor de letra): se arranca otra vez
                # desde el principio en lugar de "resumir" un final de pista.
                self._held_at_end = False
                index = self._playlist.current_index
                if index >= 0:
                    self.play_index(index)  # emite error si falla
                    return
            self._backend.resume()
            self._stream_stall_ticks = 0
            self._stream_last_position = 0
            self._stream_position_updated = time.monotonic()
            self._set_state(STATE_PLAYING)
            self._timer.start()
            return
        if self._state == STATE_PLAYING:
            return
        # stopped
        index = self._playlist.current_index
        if index < 0 and len(self._playlist) > 0:
            index = 0
        if index < 0:
            self.error_occurred.emit("Playlist vacía: abre archivos o una carpeta")
            return
        self.play_index(index)

    def pause(self) -> None:
        if self._backend is None or self._state != STATE_PLAYING:
            return
        self._backend.pause()
        self._timer.stop()
        self.clear_seek_verification()
        self._set_state(STATE_PAUSED)

    def stop(self) -> None:
        if self._backend is not None:
            try:
                self._backend.stop()
            except Exception as exc:  # noqa: BLE001
                logger.warning("stop falló: %s", exc)
        self._stream_track = None
        self._stream_stall_ticks = 0
        self._stream_reconnect_attempts = 0
        self._stream_last_position = 0
        self._stream_position_updated = 0.0
        self._timer.stop()
        self._duration = 0
        self._held_at_end = False
        self.clear_resume_position()
        self.clear_seek_verification()
        self._set_state(STATE_STOPPED)
        self.position_changed.emit(0)
        self.duration_changed.emit(0)

    def toggle_pause(self) -> None:
        if self._state == STATE_PLAYING:
            self.pause()
        else:
            self.play()

    def play_index(self, index: int) -> bool:
        track = self._playlist.set_current(index)
        if track is None:
            self.error_occurred.emit(f"Pista fuera de rango: {index}")
            return False
        return self._start_track(track)

    def next(self) -> bool:
        # Con una emisora sonando, "siguiente" no debe arrancar la lista de
        # canciones: el cambio de emisora lo gestiona la ventana principal.
        if self.is_stream:
            logger.debug("next: ignorado mientras suena la radio")
            return False
        index = self._advance_index()
        if index is None:
            logger.debug("next: ya estás en la última pista")
            return False
        return self.play_index(index)

    def prev(self) -> None:
        # Igual que next: F9/F11 o los botones Bluetooth no deben saltar de
        # la radio a las canciones locales.
        if self.is_stream:
            logger.debug("prev: ignorado mientras suena la radio")
            return
        if self._state == STATE_PLAYING and self.position_ms() > PREV_RESTART_THRESHOLD_MS:
            self.seek(0)
            return
        index = self._playlist.prev_index()
        if index is None:
            self.seek(0)
            return
        self.play_index(index)

    def seek(self, position_ms: int) -> None:
        if self._backend is None:
            self._emit_unavailable()
            return
        target = max(0, int(position_ms))
        # Un salto manual del usuario tiene prioridad sobre la reanudación.
        self.clear_resume_position()
        self.clear_seek_verification()
        self._backend.seek(target)
        self.position_changed.emit(target)
        if self._state != STATE_PLAYING:
            return
        # Tras un seek, libVLC 3 puede dejar el reloj detenido en ese punto.
        # Se reanuda explícitamente y se verifica que la posición avance.
        self._timer.start()
        with contextlib.suppress(Exception):
            self._backend.resume()
        self._seek_target_ms = target
        self._seek_attempts = 0
        QTimer.singleShot(SEEK_VERIFY_DELAY_MS, self._verify_seek_position)

    def clear_seek_verification(self) -> None:
        self._seek_target_ms = None
        self._seek_attempts = 0

    def set_resume_position(self, position_ms: int, path: str | None = None) -> None:
        target = str(path or (self.current_track.path if self.current_track else ""))
        position = max(0, int(position_ms))
        if not target or position <= 0:
            self.clear_resume_position()
            return
        self._resume_position_ms = position
        self._resume_path = target
        self._resume_attempts = 0

    def clear_resume_position(self) -> None:
        self._resume_position_ms = 0
        self._resume_path = None
        self._resume_attempts = 0

    # ------------------------------------------------------------------ volumen
    def set_volume(self, volume: int) -> None:
        clamped = max(0, min(100, int(volume)))
        self._settings.volume = clamped
        if self._backend is not None:
            self._backend.set_volume(clamped)
        self.volume_changed.emit(clamped)

    def set_muted(self, muted: bool) -> None:
        self._settings.muted = bool(muted)
        if self._backend is not None:
            self._backend.set_muted(bool(muted))

    def toggle_mute(self) -> bool:
        target = not self.is_muted()
        self.set_muted(target)
        return target

    def is_muted(self) -> bool:
        if self._backend is None:
            return self._settings.muted
        return self._backend.is_muted()

    # ------------------------------------------------------------------ estado
    def position_ms(self) -> int:
        if self._backend is None:
            return 0
        return self._backend.position_ms()

    def duration_ms(self) -> int:
        if self._backend is None:
            return 0
        return self._backend.duration_ms()

    def stream_title(self) -> str:
        if self._backend is None or not self.is_stream:
            return ""
        try:
            return str(self._backend.stream_title()).strip()
        except Exception as exc:  # noqa: BLE001 - metadatos opcionales
            logger.debug("Sin título del directo: %s", exc)
            return ""

    def shutdown(self) -> None:
        self._timer.stop()
        self._stop_watchdog()
        self.clear_resume_position()
        self.clear_seek_verification()
        if self._backend is not None:
            self._backend.release()
            self._backend = None
        self._state = STATE_STOPPED
        logger.info("Player apagado")

    # ----------------------------------------------------------------- privadas
    def _start_track(self, track: Track) -> bool:
        backend = self._backend
        if backend is None:
            self._emit_unavailable()
            return False

        self._stream_track = None
        self._held_at_end = False
        self.clear_seek_verification()
        self._merge_metadata(track)
        resume_ms = self._take_resume_position(track.path)
        try:
            backend.load(track.path)
            backend.play()
            backend.set_rate(self._speed)
        except BackendError as exc:
            logger.error("No se pudo reproducir %s: %s", track.path, exc)
            self.error_occurred.emit(str(exc))
            return False

        self._duration = 0
        self._set_state(STATE_PLAYING)
        self._timer.start()
        if resume_ms > 0:
            # VLC necesita un instante para conocer la duración antes del seek.
            QTimer.singleShot(RESUME_SEEK_DELAY_MS, self._apply_resume_position)
            self.position_changed.emit(resume_ms)
        # Orden: primero track_changed (el Notifier reacciona), luego estado.
        self.track_changed.emit(track)
        self.playback_state_changed.emit(STATE_PLAYING)
        return True

    def _take_resume_position(self, path: str) -> int:
        if not self._resume_path or self._resume_position_ms <= 0:
            return 0
        if self._resume_path != path:
            self.clear_resume_position()
            return 0
        return self._resume_position_ms

    def _apply_resume_position(self) -> None:
        backend = self._backend
        path = self._resume_path
        position = self._resume_position_ms
        if backend is None or not path or position <= 0:
            return
        current = self.current_track
        if current is None or current.path != path or self._state == STATE_STOPPED:
            return
        self._resume_attempts += 1
        backend.seek(position)
        self.position_changed.emit(position)
        # VLC puede aceptar el seek pero quedarse en otro punto si aún está
        # terminando de abrir el archivo; se comprueba y se reintenta.
        QTimer.singleShot(RESUME_VERIFY_DELAY_MS, self._verify_resume_position)

    def _verify_seek_position(self) -> None:
        backend = self._backend
        target = self._seek_target_ms
        if backend is None or target is None:
            return
        if self._state != STATE_PLAYING:
            self.clear_seek_verification()
            return
        position = backend.position_ms()
        if position > target + SEEK_VERIFY_TOLERANCE_MS:
            # El reloj avanzó normalmente: el salto quedó bien aplicado.
            self.clear_seek_verification()
            return
        if self._seek_attempts >= SEEK_MAX_ATTEMPTS:
            logger.warning(
                "El salto manual a %d ms no avanzó; VLC está en %d ms",
                target,
                position,
            )
            self.clear_seek_verification()
            return
        self._seek_attempts += 1
        logger.debug(
            "Repitiendo salto manual a %d ms (intento %d, posición %d)",
            target,
            self._seek_attempts,
            position,
        )
        backend.seek(target)
        with contextlib.suppress(Exception):
            backend.resume()
        self.position_changed.emit(target)
        QTimer.singleShot(SEEK_VERIFY_DELAY_MS, self._verify_seek_position)

    def _verify_resume_position(self) -> None:
        backend = self._backend
        path = self._resume_path
        position = self._resume_position_ms
        if backend is None or not path or position <= 0:
            return
        current = self.current_track
        if current is None or current.path != path:
            self.clear_resume_position()
            return
        if self._state == STATE_STOPPED:
            return
        if abs(backend.position_ms() - position) <= RESUME_POSITION_TOLERANCE_MS:
            self.clear_resume_position()
            return
        if self._resume_attempts >= RESUME_MAX_ATTEMPTS:
            logger.warning(
                "No se pudo reanudar en %d ms; VLC está en %d ms",
                position,
                backend.position_ms(),
            )
            self.clear_resume_position()
            return
        QTimer.singleShot(RESUME_VERIFY_DELAY_MS, self._apply_resume_position)

    def _merge_metadata(self, track: Track) -> None:
        try:
            info = read_metadata(track.path)
        except MetadataError as exc:
            logger.warning("Metadatos: %s", exc)
            info = None
        except Exception as exc:  # noqa: BLE001 - archivo corrupto u otro fallo
            logger.warning("Metadatos ilegibles para %s: %s", track.path, exc)
            info = None

        if info is not None:
            for field in _MERGED_FIELDS:
                value = getattr(info, field)
                if value is not None:
                    setattr(track, field, value)
            if info.duration_ms > 0:
                track.duration_ms = info.duration_ms

        if track.cover_path is None:
            try:
                track.cover_path = extract_cover(track.path)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Sin carátula para %s: %s", track.path, exc)

    def _set_state(self, state: str) -> None:
        if state != self._state:
            self._state = state
            self.playback_state_changed.emit(state)

    def set_audio_device(self, device: str) -> None:
        if self._backend is not None:
            try:
                self._backend.set_audio_device(device)
            except Exception as exc:  # noqa: BLE001
                logger.warning("No se pudo cambiar la salida de audio: %s", exc)

    def _backend_refresh_audio_route(self, backend: AudioBackend) -> None:
        try:
            backend.refresh_audio_route()
        except Exception as exc:  # noqa: BLE001
            logger.debug("No se pudo refrescar la salida de audio: %s", exc)

    def _poll(self) -> None:
        backend = self._backend
        if backend is None or self._state != STATE_PLAYING:
            self._timer.stop()
            return
        # Latido para el vigía de hilo: si deja de llegar, algo va mal en el
        # bucle de eventos (ventana en segundo plano, diálogo modal...).
        self._watchdog_ui_beat = time.monotonic()
        self._audio_route_ticks += 1
        if self._audio_route_ticks >= 20:  # ~5 s: detectar Bluetooth nuevo
            self._audio_route_ticks = 0
            self._backend_refresh_audio_route(backend)
        position = backend.position_ms()
        if self.is_stream:
            # Una emisora puede quedarse en Buffering/Stopped sin avisar.
            if backend.is_playing():
                self._stream_stall_ticks = 0
                self._check_stream_position(position)
            else:
                self._stream_stall_ticks += 1
                if self._stream_stall_ticks >= STREAM_STALL_TICKS:
                    self._reconnect_stream()
        self.position_changed.emit(position)
        duration = backend.duration_ms()
        if duration != self._duration:
            self._duration = duration
            self.duration_changed.emit(duration)

    def _on_backend_finished(self) -> None:
        self._backend_finished.emit()

    def _on_backend_error(self, message: str) -> None:
        self._backend_error.emit(message)

    def _check_stream_position(self, position: int) -> None:
        now = time.monotonic()
        if position <= 0:
            # Algunas emisoras no publican un reloj; no se puede usar.
            self._stream_position_updated = now
            return
        if position != self._stream_last_position:
            self._stream_last_position = position
            self._stream_position_updated = now
            return
        elapsed = now - self._stream_position_updated
        if elapsed >= STREAM_POSITION_STALL_S:
            logger.warning(
                "El reloj de la radio lleva %.0f s congelado en %d ms", elapsed, position
            )
            self._reconnect_stream()

    # ------------------------------------------------- vigía (segundo plano)
    def _start_watchdog(self) -> None:
        """Arranca el vigía de radio en su propio hilo (si no lo estaba)."""
        thread = self._watchdog_thread
        if thread is not None and thread.is_alive():
            return
        self._watchdog_stop.clear()
        thread = threading.Thread(
            target=self._watchdog_loop,
            name="pyamp-stream-watchdog",
            daemon=True,
        )
        self._watchdog_thread = thread
        thread.start()

    def _stop_watchdog(self) -> None:
        self._watchdog_stop.set()
        thread = self._watchdog_thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=1.0)
        self._watchdog_thread = None

    def _watchdog_loop(self) -> None:
        while not self._watchdog_stop.wait(STREAM_WATCHDOG_INTERVAL_S):
            try:
                self._watchdog_step()
            except Exception:  # noqa: BLE001 - el vigía nunca debe morir
                logger.debug("Vigía de radio: fallo al comprobar", exc_info=True)

    def _watchdog_step(self) -> None:
        """Comprobación del directo desde el hilo propio (solo lectura)."""
        if self._stream_track is None or self._backend is None:
            return
        if self._state != STATE_PLAYING:
            return
        now = time.monotonic()
        ui_age = now - self._watchdog_ui_beat
        position_age = now - self._stream_position_updated
        if (
            self._stream_last_position > 0
            and position_age >= STREAM_POSITION_STALL_S
            and now - self._stream_last_reconnect >= STREAM_RECONNECT_COOLDOWN_S
            and not self._watchdog_reconnect_pending
        ):
            self._watchdog_reconnect_pending = True
            logger.warning(
                "Vigía en segundo plano: reloj del directo congelado hace %.0f s",
                position_age,
            )
            self._watchdog_reconnect.emit()
            return
        if ui_age >= STREAM_WATCHDOG_UI_STALL_S and not self._watchdog_repair_pending:
            self._watchdog_repair_pending = True
            logger.warning(
                "Vigía en segundo plano: sin latido de la interfaz hace %.0f s",
                ui_age,
            )
            self._watchdog_repair.emit()

    def _repair_stream_polling(self) -> None:
        """(Hilo de UI) Reactiva el sondeo si la emisora sigue sonando."""
        self._watchdog_repair_pending = False
        if self._backend is None or self._stream_track is None:
            return
        if self._state != STATE_PLAYING:
            return
        self._watchdog_ui_beat = time.monotonic()
        if not self._timer.isActive():
            logger.info("Sondeo de posición reactivado para la emisora en curso")
            self._timer.start()

    def _schedule_auto_advance(self) -> None:
        if self.is_stream:
            QTimer.singleShot(AUTO_ADVANCE_DELAY_MS, self._reconnect_stream)
            return
        if self.hold_at_end:
            # Editor de letra: al terminar no se escucha la siguiente; la
            # pista queda en pausa esperando al usuario.
            QTimer.singleShot(AUTO_ADVANCE_DELAY_MS, self._hold_end)
            return
        QTimer.singleShot(AUTO_ADVANCE_DELAY_MS, self._auto_advance)

    def _hold_end(self) -> None:
        """Retiene la pista al terminar (modo edición de letra).

        La canción queda cargada y en pausa desde el principio: si el usuario
        vuelve a pulsar Reproducir, arranca de cero.
        """
        backend = self._backend
        track = self._playlist.current()
        if backend is None or track is None or self._state == STATE_STOPPED:
            return
        try:
            backend.load(track.path)
        except Exception as exc:  # noqa: BLE001 - archivo ilegible o fuera
            logger.debug("No se pudo retener la pista: %s", exc)
            return
        self._timer.stop()
        self.clear_seek_verification()
        self.clear_resume_position()
        self._held_at_end = True
        self._set_state(STATE_PAUSED)
        self.position_changed.emit(0)
        logger.info("Pista retenida al final (modo edición): %s", track.display_name)

    def _reconnect_stream(self) -> None:
        self._watchdog_reconnect_pending = False
        track = self._stream_track
        backend = self._backend
        if track is None or backend is None or self._state != STATE_PLAYING:
            return
        now = time.monotonic()
        if now - self._stream_last_reconnect < STREAM_RECONNECT_COOLDOWN_S:
            return
        self._stream_last_reconnect = now
        self._stream_reconnect_attempts += 1
        self._stream_stall_ticks = 0
        self._stream_last_position = 0
        self._stream_position_updated = now
        logger.warning(
            "Reconectando radio %s (intento %d): %s",
            track.display_name,
            self._stream_reconnect_attempts,
            track.path,
        )
        self.stream_reconnecting.emit(track.display_name)
        try:
            backend.load(track.path)
            backend.play()
            backend.set_rate(1.0)
        except Exception as exc:  # noqa: BLE001 - la red puede fallar
            logger.warning("Reconexión de radio falló: %s", exc)
            return
        self.stream_reconnected.emit(track.display_name)

    def _auto_advance(self) -> None:
        # Repetir = repetir la pista actual una sola vez y desactivarse.
        if self._repeat:
            current = self._playlist.current_index
            self._repeat = False
            self._settings.repeat = False
            self.repeat_consumed.emit()
            if current >= 0:
                self.play_index(current)
                return
        index = self._advance_index()
        if index is None:
            logger.info("Fin de la playlist")
            self.stop()
            return
        self.play_index(index)

    def _advance_index(self) -> int | None:
        size = len(self._playlist)
        if size == 0:
            return None
        current = self._playlist.current_index
        if self._shuffle and size > 1:
            return self._weighted_shuffle_index(current)
        candidate = self._playlist.next_index()
        if candidate is not None:
            return candidate
        return None

    #: Peso extra de las pistas favoritas al barajar.
    FAVORITE_SHUFFLE_WEIGHT = 1.0

    def _weighted_shuffle_index(self, current: int) -> int:
        # Cualquier índice salvo el actual; las favoritas tienen más opciones.
        candidates = [index for index in range(len(self._playlist)) if index != current]
        weights = [
            self.FAVORITE_SHUFFLE_WEIGHT if self._playlist[index].is_favorite else 1.0
            for index in candidates
        ]
        return random.choices(candidates, weights=weights, k=1)[0]

    def _handle_backend_error(self, message: str) -> None:
        if self.is_stream and self._state == STATE_PLAYING:
            logger.warning("Error en radio (%s); se reintenta la conexión", message)
            self._reconnect_stream()
            return
        logger.error("Backend: %s", message)
        self.error_occurred.emit(message)

    def _select_without_playing(self, index: int) -> None:
        self._stream_track = None
        self._playlist.set_current(index)

    def _emit_unavailable(self) -> None:
        message = self._audio_error_msg or "Backend de audio no disponible"
        logger.error(message)
        self.error_occurred.emit(message)
