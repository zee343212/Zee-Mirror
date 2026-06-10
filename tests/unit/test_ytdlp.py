import pytest

from bot.utils.ytdlp import strip_ansi, YtDlpTask


def test_strip_ansi():
    assert strip_ansi("\x1b[31mHello\x1b[0m") == "Hello"
    assert strip_ansi("\x1b[1;32m100%\x1b[0m") == "100%"
    assert strip_ansi("no ansi") == "no ansi"
    assert strip_ansi("") == ""


def test_ytdlp_task_defaults():
    task = YtDlpTask("https://youtube.com/watch?v=test")
    assert task.url == "https://youtube.com/watch?v=test"
    assert task.status == "Downloading"
    assert task.name == "Unknown"
    assert task.progress_percentage == 0.0
    assert task.is_complete is False
    assert task.is_failed is False
    assert task.error_message == ""
    assert task.file_path is None
    assert task.gid is not None
    assert len(task.gid) == 10


def test_ytdlp_task_multiple_instances():
    task1 = YtDlpTask("http://url1")
    task2 = YtDlpTask("http://url2")
    assert task1.gid != task2.gid
