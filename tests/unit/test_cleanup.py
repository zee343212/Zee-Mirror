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
