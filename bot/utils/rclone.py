import asyncio
import re
from typing import Callable, Optional
from bot.utils.logger import log


class RcloneWrapper:
    def __init__(self, config_path="/app/config/rclone.conf"):
        self.config_path = config_path

    async def _read_progress(self, process, progress_callback, cancel_event, pattern, on_process_started=None):
        if on_process_started:
            on_process_started(process)
        while True:
            if cancel_event and cancel_event.is_set():
                process.kill()
                return
            try:
                line = await asyncio.wait_for(process.stdout.readline(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            if not line:
                break
            decoded_line = line.decode('utf-8').strip()
            match = pattern.search(decoded_line)
            if match and progress_callback:
                uploaded = match.group(1)
                total = match.group(2)
                percentage = float(match.group(3))
                speed = match.group(4)
                eta = match.group(5)
                asyncio.create_task(progress_callback(percentage, speed, uploaded, total, eta))

    async def _run(self, cmd, progress_callback=None, cancel_event=None, on_process_started=None):
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT
            )
            if on_process_started:
                on_process_started(process)
            await process.wait()
            return process.returncode == 0
        except Exception as e:
            log.error(f"Rclone error: {e}")
            return False

    async def upload(self, source_path, destination="gdrive:", progress_callback=None, cancel_event=None, on_process_started=None):
        cmd = [
            "rclone", "copy",
            "--config", self.config_path,
            source_path, destination,
            "--stats", "1s",
            "--stats-one-line"
        ]
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT
            )
            if on_process_started:
                on_process_started(process)

            pattern = re.compile(r"([\d.]+[A-Za-z]+)\s*/\s*([\d.]+[A-Za-z]+),\s*([\d.]+)%,\s*([\d.]+[A-Za-z]+/s),\s*ETA\s*(.+)")

            while True:
                if cancel_event and cancel_event.is_set():
                    process.kill()
                    break
                try:
                    line = await asyncio.wait_for(process.stdout.readline(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                if not line:
                    break
                decoded_line = line.decode('utf-8').strip()
                match = pattern.search(decoded_line)
                if match and progress_callback:
                    uploaded = match.group(1)
                    total = match.group(2)
                    percentage = float(match.group(3))
                    speed = match.group(4)
                    eta = match.group(5)
                    asyncio.create_task(progress_callback(percentage, speed, uploaded, total, eta))

            await process.wait()
            return process.returncode == 0
        except Exception as e:
            log.error(f"Rclone upload error: {e}")
            return False

    async def get_link(self, remote_path):
        cmd = ["rclone", "link", "--config", self.config_path, remote_path]
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            if process.returncode == 0:
                return stdout.decode().strip()
            else:
                log.error(f"Rclone link error: {stderr.decode()}")
                return None
        except Exception as e:
            log.error(f"Rclone link exception: {e}")
            return None

    async def clone(self, source_path, destination, progress_callback=None, cancel_event=None, on_process_started=None):
        cmd = [
            "rclone", "copy",
            "--config", self.config_path,
            source_path, destination,
            "--drive-server-side-across-configs",
            "--stats", "1s",
            "--stats-one-line"
        ]
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT
            )
            if on_process_started:
                on_process_started(process)

            stats_pattern = re.compile(r'(?P<uploaded>[\d.]+\s[A-Za-z]+)\s/\s(?P<total>[\d.]+\s[A-Za-z]+),\s(?P<percentage>[\d]+)%,\s(?P<speed>[\d.]+\s[A-Za-z]+/s),\sETA\s(?P<eta>[\w\d\s]+)')

            while True:
                if cancel_event and cancel_event.is_set():
                    process.kill()
                    break
                try:
                    line = await asyncio.wait_for(process.stdout.readline(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                if not line:
                    break
                decoded_line = line.decode('utf-8').strip()
                match = stats_pattern.search(decoded_line)
                if match and progress_callback:
                    percentage = float(match.group('percentage'))
                    speed = match.group('speed')
                    uploaded = match.group('uploaded')
                    total = match.group('total')
                    eta = match.group('eta')
                    await progress_callback(percentage, speed, uploaded, total, eta)

            await process.wait()
            return process.returncode == 0
        except Exception as e:
            log.error(f"Rclone clone error: {e}")
            return False
rclone = RcloneWrapper()
