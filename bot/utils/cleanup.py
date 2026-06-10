import os
import shutil

from bot.utils.logger import log


def clean_target(path):
    if not path or not os.path.exists(path):
        return
    try:
        if os.path.isfile(path):
            os.remove(path)
        else:
            shutil.rmtree(path)
        log.info(f"Cleaned up: {path}")
    except Exception as e:
        log.error(f"Cleanup error for {path}: {e}")
