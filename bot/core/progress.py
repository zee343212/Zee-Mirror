import time

from bot.utils.logger import log


class RcloneProgressReporter:
    def __init__(self, task, task_manager, name, upload_start_time=None):
        self.task = task
        self.task_manager = task_manager
        self.name = name
        self.upload_start_time = upload_start_time or time.time()

    async def __call__(self, percentage, speed, uploaded, total, eta):
        try:
            from bot.utils.formatters import format_rclone_status
            text = format_rclone_status(self.name, percentage, speed, uploaded, total, eta, self.upload_start_time)
            await self.task_manager.update_task_progress(self.task.task_id, text)
        except Exception as e:
            log.warning(f"RcloneProgressReporter error: {e}")


class TelegramUploadProgress:
    def __init__(self, task, task_manager, part_name, upload_start_time=None):
        self.task = task
        self.task_manager = task_manager
        self.part_name = part_name
        self.upload_start_time = upload_start_time or time.time()
        self.last_update_time = 0

    async def __call__(self, current, total):
        try:
            if self.task.cancel_event.is_set():
                from pyrogram.client import Client
                Client.stop_transmission()
                return
            now = time.time()
            if now - self.last_update_time < 3:
                return
            self.last_update_time = now

            from bot.utils.formatters import get_readable_file_size
            percentage = current / total * 100 if total > 0 else 0
            elapsed_seconds = now - self.upload_start_time
            speed_bytes = current / elapsed_seconds if elapsed_seconds > 0 else 0
            eta_seconds = (total - current) / speed_bytes if speed_bytes > 0 else 0

            speed_str = f"{get_readable_file_size(speed_bytes)}/s"
            eta_str = f"{int(eta_seconds)}s"

            from bot.utils.formatters import format_telegram_status
            text = format_telegram_status(
                self.part_name, percentage, speed_str,
                get_readable_file_size(current), get_readable_file_size(total),
                eta_str, self.upload_start_time,
            )
            await self.task_manager.update_task_progress(self.task.task_id, text)
        except Exception as e:
            log.warning(f"TelegramUploadProgress error: {e}")
