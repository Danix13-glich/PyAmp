from __future__ import annotations

from types import SimpleNamespace

from app.audio.vlc_backend import VlcBackend


class _FakePlayer:
    def __init__(self, state: str) -> None:
        self.state = state
        self.volume: int | None = None
        self.muted: bool | None = None

    def get_state(self) -> str:
        return self.state

    def audio_set_volume(self, volume: int) -> None:
        self.volume = volume

    def audio_set_mute(self, muted: bool) -> None:
        self.muted = muted


def _backend(state: str) -> VlcBackend:
    backend = object.__new__(VlcBackend)
    backend._vlc = SimpleNamespace(  # type: ignore[attr-defined]
        State=SimpleNamespace(
            Playing="playing",
            Paused="paused",
            Buffering="buffering",
            Stopped="stopped",
        )
    )
    backend._player = _FakePlayer(state)  # type: ignore[attr-defined]
    backend._volume = 42  # type: ignore[attr-defined]
    backend._muted = True  # type: ignore[attr-defined]
    backend._audio_dirty = True  # type: ignore[attr-defined]
    backend._has_media = True  # type: ignore[attr-defined]
    backend._last_audio_device = ""  # type: ignore[attr-defined]
    return backend


def test_audio_volume_is_applied_while_paused() -> None:
    backend = _backend("paused")

    assert backend._apply_audio_if_ready() is True  # noqa: SLF001 - tests
    assert backend._player.volume == 42  # type: ignore[attr-defined]  # noqa: SLF001
    assert backend._player.muted is True  # type: ignore[attr-defined]  # noqa: SLF001
    assert backend._audio_dirty is False  # noqa: SLF001 - tests


def test_audio_volume_waits_until_the_device_has_media() -> None:
    backend = _backend("stopped")

    assert backend._apply_audio_if_ready() is False  # noqa: SLF001 - tests
    assert backend._player.volume is None  # type: ignore[attr-defined]  # noqa: SLF001
    assert backend._audio_dirty is True  # noqa: SLF001 - tests


def test_set_audio_device_reschedules_route_when_paused() -> None:
    backend = _backend("paused")
    backend._audio_dirty = False  # noqa: SLF001 - tests
    scheduled: list[bool] = []
    backend._schedule_audio_route = lambda *, force: scheduled.append(force)  # type: ignore[method-assign]

    backend.set_audio_device("alsa")

    assert scheduled == [True]
    assert backend._audio_dirty is True  # noqa: SLF001 - tests
