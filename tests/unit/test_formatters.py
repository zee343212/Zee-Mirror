import time

from bot.utils.formatters import (
    create_progress_bar,
    get_readable_file_size,
    get_time_elapsed,
)


def test_create_progress_bar_zero():
    result = create_progress_bar(0.0, 10)
    assert result == "[□" + "□" * 9 + "]" or result == "[□□□□□□□□□□]"


def test_create_progress_bar_full():
    result = create_progress_bar(100.0, 10)
    assert result == "[■■■■■■■■■■]"


def test_create_progress_bar_half():
    result = create_progress_bar(50.0, 10)
    assert result == "[■■■■■□□□□□]"


def test_create_progress_bar_clamped_below():
    result = create_progress_bar(-10.0, 10)
    assert result == "[□□□□□□□□□□]"


def test_create_progress_bar_clamped_above():
    result = create_progress_bar(150.0, 10)
    assert result == "[■■■■■■■■■■]"


def test_get_readable_file_size_bytes():
    assert get_readable_file_size(0) == "0B"
    assert get_readable_file_size(500) == "500.00 B"


def test_get_readable_file_size_kb():
    result = get_readable_file_size(2048)
    assert result == "2.00 KB"


def test_get_readable_file_size_mb():
    result = get_readable_file_size(1048576)
    assert result == "1.00 MB"


def test_get_readable_file_size_gb():
    result = get_readable_file_size(1073741824)
    assert result == "1.00 GB"


def test_get_readable_file_size_none():
    assert get_readable_file_size(None) == "0B"


def test_get_time_elapsed_zero():
    result = get_time_elapsed(time.time())
    assert result.startswith("00:00:0")


def test_get_time_elapsed_none():
    result = get_time_elapsed(None)
    assert result == "00:00:00"
