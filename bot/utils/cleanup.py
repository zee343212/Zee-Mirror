import os
import shutil
import tempfile

from bot.config import DOWNLOAD_DIR
from bot.utils.logger import log

_ALLOWED_PREFIXES = [
    os.path.realpath(p) for p in
    [DOWNLOAD_DIR, tempfile.gettempdir(), "/tmp", "/app/data"]
    if p
]


def _is_safe_path(path: str) -> bool:
    real = os.path.realpath(os.path.normpath(path))
    for prefix in _ALLOWED_PREFIXES:
        if real.startswith(prefix + os.sep) or real == prefix:
            return True
    return False


def safe_clean_target(path: str | None) -> bool:
    if not path or not os.path.exists(path):
        return False
    if not _is_safe_path(path):
        log.warning(f"Blocked cleanup of path outside allowed directories: {path}")
        return False
    try:
        if os.path.isfile(path) or os.path.islink(path):
            os.remove(path)
        else:
            shutil.rmtree(path)
        log.info(f"Cleaned up: {path}")
        return True
    except Exception as e:
        log.error(f"Cleanup error for {path}: {e}")
        return False


def check_disk_space(path: str, required_bytes: int, min_free_bytes: int = 500 * 1024 * 1024) -> bool:
    try:
        target = os.path.dirname(os.path.realpath(path)) if os.path.isfile(path) else os.path.realpath(path)
        stat = shutil.disk_usage(target)
        free = stat.free
        if free < required_bytes:
            log.error(f"Insufficient disk space at {path}: {free} bytes free, need {required_bytes}")
            return False
        if free < min_free_bytes:
            log.warning(f"Low disk space at {path}: only {free} bytes free")
        return True
    except Exception as e:
        log.error(f"Disk space check failed for {path}: {e}")
        return False


def clean_target(path: str | None) -> bool:
    return safe_clean_target(path)
