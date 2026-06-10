import os
import tempfile

from bot.utils.cleanup import clean_target


def test_clean_target_file():
    with tempfile.NamedTemporaryFile(delete=False) as f:
        tmp_path = f.name

    assert os.path.exists(tmp_path)
    clean_target(tmp_path)
    assert not os.path.exists(tmp_path)


def test_clean_target_directory():
    tmp_dir = tempfile.mkdtemp()
    assert os.path.exists(tmp_dir)
    clean_target(tmp_dir)
    assert not os.path.exists(tmp_dir)


def test_clean_target_nonexistent():
    clean_target("/nonexistent/path")  # should not raise


def test_clean_target_none():
    clean_target(None)  # should not raise


def test_clean_target_empty():
    clean_target("")  # should not raise


def test_safe_clean_target_outside_allowed():
    from bot.utils.cleanup import _is_safe_path, safe_clean_target
    assert not _is_safe_path("/etc/passwd")
    assert not _is_safe_path("/usr/bin/sh")
    assert not _is_safe_path("../../etc")
    result = safe_clean_target("/etc/nonexistent_test_file")
    assert result is False


def test_check_disk_space():
    from bot.utils.cleanup import check_disk_space
    result = check_disk_space(os.getcwd(), required_bytes=0)
    assert result is True


def test_safe_clean_target_allows_temp():
    from bot.utils.cleanup import safe_clean_target
    with tempfile.NamedTemporaryFile(delete=False) as f:
        tmp_path = f.name
    assert os.path.exists(tmp_path)
    result = safe_clean_target(tmp_path)
    assert result is True
    assert not os.path.exists(tmp_path)
