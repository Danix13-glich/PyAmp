from __future__ import annotations

from app.utils.time_format import format_duration, format_time


def test_elapsed_time_stays_truncated() -> None:
    assert format_time(213_821) == "3:33"


def test_total_duration_rounds_like_the_search_result() -> None:
    assert format_duration(213_821) == "3:34"
    assert format_duration(214_000) == "3:34"


def test_total_duration_keeps_hours() -> None:
    assert format_duration(3_600_000) == "1:00:00"
    assert format_duration(3_661_400) == "1:01:01"
