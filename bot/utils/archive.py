import asyncio
import os

from bot.utils.logger import log


async def create_zip(source_path: str, dest_zip_path: str | None = None) -> str | None:
    if not dest_zip_path:
        dest_zip_path = source_path + ".zip"

    log.info(f"Zipping {source_path} to {dest_zip_path}")
    base_name = os.path.basename(source_path)
    dir_name = os.path.dirname(source_path)

    cmd = ["zip", "-r", dest_zip_path, base_name]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, cwd=dir_name,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await proc.wait()
        return dest_zip_path if proc.returncode == 0 else None
    except Exception as e:
        log.error(f"Zip error: {e}")
        return None


async def extract_archive(archive_path: str, dest_dir: str | None = None) -> str | None:
    if not dest_dir:
        dest_dir = os.path.splitext(archive_path)[0]

    dest_dir = os.path.realpath(os.path.normpath(dest_dir))
    os.makedirs(dest_dir, exist_ok=True)
    log.info(f"Extracting {archive_path} to {dest_dir}")

    cmd = ["7z", "x", archive_path, f"-o{dest_dir}", "-y"]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await proc.wait()
        if proc.returncode != 0:
            return None

        for root, dirs, files in os.walk(dest_dir):
            for name in files:
                filepath = os.path.realpath(os.path.join(root, name))
                if not filepath.startswith(dest_dir):
                    os.remove(filepath)
                    log.warning(f"Removed path traversal file: {filepath}")
            for name in dirs:
                dirpath = os.path.realpath(os.path.join(root, name))
                if not dirpath.startswith(dest_dir):
                    log.warning(f"Skipped path traversal dir: {dirpath}")

        return dest_dir
    except Exception as e:
        log.error(f"Unzip error: {e}")
        return None
