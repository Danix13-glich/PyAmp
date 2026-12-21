from __future__ import annotations


def _format_seconds(total: int) -> str:
    hours, rest = divmod(total, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


def format_time(ms: int | float | None) -> str:
    total = 0 if ms is None or ms != ms else max(0, int(ms)) // 1000  # None o NaN -> 0
    return _format_seconds(total)


def format_duration(ms: int | float | None) -> str:
    """Duración total redondeada al segundo más cercano.

    Las fuentes externas (YouTube) dan segundos enteros y los archivos
    locales suelen durar una fracción menos: redondear evita que la misma
    canción muestre 3:34 en Descargas y 3:33 al reproducirla.
    """
    total = 0 if ms is None or ms != ms else (max(0, int(ms)) + 500) // 1000  # None o NaN -> 0
    return _format_seconds(total)


def format_remaining(ms: int | float | None) -> str:
    return f"-{format_time(ms)}"


def parse_time(text: str) -> int:
    parts = text.strip().split(":")
    if not 2 <= len(parts) <= 3:
        raise ValueError(f"Tiempo no válido: {text!r}")
    numbers = [int(p) for p in parts]
    if len(numbers) == 2:
        minutes, seconds = numbers
        hours = 0
    else:
        hours, minutes, seconds = numbers
    return ((hours * 60 + minutes) * 60 + seconds) * 1000
