import asyncio
import concurrent.futures
import os
import time
import uuid
from dataclasses import dataclass
from typing import Optional

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.config import RCLONE_DESTINATION
from bot.core.progress import RcloneProgressReporter, TelegramUploadProgress
from bot.core.task_manager import Task, TaskStatus, task_manager
from bot.utils.aria2 import aria2
from bot.utils.cleanup import clean_target
from bot.utils.formatters import get_readable_file_size, get_time_elapsed
from bot.utils.logger import log
from bot.utils.rclone import rclone
from bot.utils.ytdlp import YtDlpTask, extract_and_download

_POLL_INTERVAL_MIN = 1.0
_POLL_INTERVAL_MAX = 5.0
_POLL_IDLE_THRESHOLD = 30
_UPLOAD_TIMEOUT = int(os.getenv("RCLONE_TIMEOUT", "1800"))
_YTDL_WORKERS = int(os.getenv("YTDL_WORKERS", "2"))

_ytdl_executor = concurrent.futures.ThreadPoolExecutor(max_workers=_YTDL_WORKERS, thread_name_prefix="ytdl")


@dataclass
class TaskResult:
    success: bool
    message: str
    keyboard: Optional[InlineKeyboardMarkup] = None
    task_id: str = ""


class TaskExecutor:

    @staticmethod
    async def mirror(url: str, user_id: int, chat_id: int, client, options: dict | None = None) -> TaskResult:
        async with task_manager.semaphore:
            options = options or {}
            do_zip = options.pop("zip", False)
            do_unzip = options.pop("unzip", False)

            download = aria2.add_download(url, options=options)
            if not download:
                return TaskResult(success=False, message="❌ Failed to add download to Aria2c.")

            task = Task(
                task_id=download.gid,
                user_id=user_id,
                chat_id=chat_id,
                message_id=0,
                url=url,
                status=TaskStatus.DOWNLOADING,
                is_aria2=True,
                gid=download.gid,
            )
            if task_manager.add_task(task) is None:
                return TaskResult(success=False, message="❌ Task queue is full. Try again later.")
            await task_manager.send_or_update_status_message(client, chat_id)

        start_time = time.time()
        result = await TaskExecutor._poll_aria2_download(task, download, client, chat_id, start_time)

        if result.success and (do_zip or do_unzip):
            file_path = os.path.join(download.dir, download.name)
            if do_zip:
                task_manager.update_task_progress(task.task_id, "**🗜 Zipping file/folder...**")
                from bot.utils.archive import create_zip
                zipped_path = await create_zip(file_path)
                if zipped_path:
                    file_path = zipped_path
                    download.name = os.path.basename(file_path)
            elif do_unzip:
                task_manager.update_task_progress(task.task_id, "**📂 Extracting archive...**")
                from bot.utils.archive import extract_archive
                extracted_path = await extract_archive(file_path)
                if extracted_path:
                    file_path = extracted_path
                    download.name = os.path.basename(file_path)

        if result.success:
            async with task_manager.upload_semaphore:
                upload_result = await TaskExecutor._upload_to_rclone(task, download, client, chat_id, start_time)
            return upload_result

        return result

    @staticmethod
    async def leech(url: str, user_id: int, chat_id: int, client) -> TaskResult:
        async with task_manager.semaphore:
            download = aria2.add_download(url)
            if not download:
                return TaskResult(success=False, message="❌ Failed to add download.")

            task = Task(
                task_id=download.gid,
                user_id=user_id,
                chat_id=chat_id,
                message_id=0,
                url=url,
                status=TaskStatus.DOWNLOADING,
                is_aria2=True,
                gid=download.gid,
            )
            if task_manager.add_task(task) is None:
                return TaskResult(success=False, message="❌ Task queue is full. Try again later.")
            await task_manager.send_or_update_status_message(client, chat_id)

        start_time = time.time()
        result = await TaskExecutor._poll_aria2_download(task, download, client, chat_id, start_time)

        if result.success:
            file_path = os.path.join(download.dir, download.name)
            await task_manager.update_task_progress(task.task_id, "**✂️ Checking file size for splitting...**")

            from bot.utils.splitter import split_file
            parts = await split_file(file_path, split_size=1900*1024*1024)

            async with task_manager.upload_semaphore:
                for part in parts:
                    if task.cancel_event.is_set():
                        break

                    upload_start_time = time.time()
                    part_name = os.path.basename(part)
                    from bot.utils.formatters import format_telegram_status
                    initial_upload_text = format_telegram_status(
                        part_name, 0.0, "0B/s",
                        "0B",
                        get_readable_file_size(os.path.getsize(part)),
                        "~", upload_start_time,
                    )
                    await task_manager.update_task_progress(task.task_id, initial_upload_text)

                    tracker = TelegramUploadProgress(task, task_manager, part_name, upload_start_time)
                    try:
                        await client.send_document(
                            chat_id=chat_id,
                            document=part,
                            progress=tracker
                        )
                    except Exception as e:
                        log.error(f"Leech upload failed for part {part_name}: {e}")

                if task.cancel_event.is_set():
                    return TaskResult(success=False, message=f"❌ Upload cancelled: `{download.name}`")

                task.status = TaskStatus.COMPLETE
                elapsed = get_time_elapsed(start_time)

                for part in parts:
                    clean_target(part)
                if len(parts) > 1:
                    clean_target(file_path)
                try:
                    download.remove(force=True, files=True)
                except Exception as e:
                    log.warning(f"Failed to remove aria2 download {download.gid}: {e}")
                task_manager.remove_task(task.task_id)

                msg = (
                    f"✅ **Successfully Leeched!**\n"
                    f"**Name:** `{download.name}`\n"
                    f"**Size:** `{download.total_length_string()}`\n"
                    f"**Elapsed:** `{elapsed}`"
                )
                return TaskResult(success=True, message=msg)

        return result

    @staticmethod
    async def ytdl(url: str, user_id: int, chat_id: int, client) -> TaskResult:
        async with task_manager.semaphore:
            ytdl_task = YtDlpTask(url)
            task_id = str(uuid.uuid4())
            ytdl_task.gid = task_id

            tm_task = Task(
                task_id=task_id,
                user_id=user_id,
                chat_id=chat_id,
                message_id=0,
                url=url,
                name=ytdl_task.name,
                status=TaskStatus.DOWNLOADING,
            )
            if task_manager.add_task(tm_task) is None:
                return TaskResult(success=False, message="❌ Task queue is full. Try again later.")
            await task_manager.send_or_update_status_message(client, chat_id)

        loop = asyncio.get_event_loop()
        loop.run_in_executor(_ytdl_executor, extract_and_download, ytdl_task)

        start_time = time.time()
        poll_interval = _POLL_INTERVAL_MIN
        idle_count = 0

        while True:
            await asyncio.sleep(poll_interval)

            if ytdl_task.name and tm_task.name != ytdl_task.name:
                tm_task.name = ytdl_task.name

            if tm_task.cancel_event.is_set():
                ytdl_task.is_failed = True
                ytdl_task.error_message = "Cancelled by user"
                task_manager.remove_task(task_id)
                return TaskResult(success=False, message=f"❌ Task cancelled: `{url}`")

            if ytdl_task.is_complete:
                async with task_manager.upload_semaphore:
                    upload_result = await TaskExecutor._upload_ytdl_file(
                        tm_task, ytdl_task, client, chat_id, start_time,
                    )
                return upload_result

            if ytdl_task.is_failed:
                if ytdl_task.file_path:
                    clean_target(ytdl_task.file_path)
                task_manager.remove_task(task_id)
                return TaskResult(
                    success=False,
                    message=f"❌ Download failed for `{ytdl_task.name}`: `{ytdl_task.error_message}`",
                )

            from bot.utils.formatters import format_ytdl_status
            text = format_ytdl_status(ytdl_task)
            text += f"\n\n/cancel {task_id}"
            await task_manager.update_task_progress(task_id, text)

            idle_count += 1
            if idle_count % 10 == 0:
                poll_interval = min(poll_interval + 0.5, _POLL_INTERVAL_MAX)
            else:
                poll_interval = _POLL_INTERVAL_MIN

    @staticmethod
    async def clone(src_path: str, user_id: int, chat_id: int, client) -> TaskResult:
        async with task_manager.semaphore:
            from bot.handlers.clone import extract_gdrive_id, get_gdrive_name
            name = os.path.basename(src_path) or "Cloned_Folder"

            if "drive.google.com" in src_path:
                folder_id = extract_gdrive_id(src_path)
                if folder_id:
                    remote_name = RCLONE_DESTINATION.split(":")[0]
                    src_path = f"{remote_name},root_folder_id={folder_id}:"
                    real_name = get_gdrive_name(src_path)
                    name = real_name if real_name else f"Cloned_{folder_id}"
                else:
                    return TaskResult(success=False, message="❌ Failed to extract Google Drive ID from the link.")

            task_id = str(uuid.uuid4())
            tm_task = Task(
                task_id=task_id,
                user_id=user_id,
                chat_id=chat_id,
                message_id=0,
                url=src_path,
                name=name,
                status=TaskStatus.UPLOADING,
            )
            if task_manager.add_task(tm_task) is None:
                return TaskResult(success=False, message="❌ Task queue is full. Try again later.")
            await task_manager.send_or_update_status_message(client, chat_id)

        upload_start_time = time.time()
        reporter = RcloneProgressReporter(tm_task, task_manager, name, upload_start_time)
        initial_text = (
            f"**Uploading:** `{name}`\n[□□□□□□□□□□] 0.0%\n"
            f"**Processed:** 0B/~\n**Size:** ~\n**Speed:** 0B/s\n"
            f"**ETA:** ~\n\n/cancel {task_id}"
        )
        await task_manager.update_task_progress(task_id, initial_text)

        def on_process(proc):
            task_manager.register_process(task_id, proc)

        dest_path = f"{RCLONE_DESTINATION.rstrip('/')}/{name}"

        async with task_manager.upload_semaphore:
            success = await rclone.clone(
                src_path, dest_path,
                progress_callback=reporter,
                cancel_event=tm_task.cancel_event,
                on_process_started=on_process,
            )

        if tm_task.cancel_event.is_set():
            task_manager.remove_task(task_id)
            return TaskResult(success=False, message=f"❌ Clone cancelled: `{name}`")

        if success:
            link = await rclone.get_link(dest_path)
            elapsed = get_time_elapsed(upload_start_time)
            msg = f"✅ **Successfully Cloned!**\n**Name:** `{name}`\n**Elapsed:** `{elapsed}`"
            keyboard = None
            if link:
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("☁️ Cloud Link", url=link)]
                ])
            task_manager.remove_task(task_id)
            return TaskResult(success=True, message=msg, keyboard=keyboard)

        task_manager.remove_task(task_id)
        return TaskResult(success=False, message=f"❌ Clone failed for: `{src_path}`")

    @staticmethod
    async def _poll_aria2_download(task, download, client, chat_id, start_time):
        poll_interval = _POLL_INTERVAL_MIN
        idle_count = 0

        while True:
            await asyncio.sleep(poll_interval)

            if task.cancel_event.is_set():
                try:
                    dl = aria2.get_download(download.gid)
                    if dl:
                        dl.remove(force=True, files=True)
                except Exception as e:
                    log.warning(f"Error removing cancelled aria2 download {download.gid}: {e}")
                task_manager.remove_task(task.task_id)
                return TaskResult(success=False, message=f"❌ Task cancelled: `{task.url}`")

            dl = aria2.get_download(download.gid)
            if not dl:
                task_manager.remove_task(task.task_id)
                return TaskResult(success=False, message="❌ Download vanished from Aria2.")

            if dl.is_complete:
                task.status = TaskStatus.UPLOADING
                return TaskResult(success=True, message="", task_id=task.task_id)

            if dl.has_failed:
                error_msg = dl.error_message if hasattr(dl, 'error_message') else "Unknown error"
                try:
                    dl.remove(force=True, files=True)
                except Exception as e:
                    log.warning(f"Failed to remove failed aria2 download {download.gid}: {e}")
                task_manager.remove_task(task.task_id)
                return TaskResult(success=False, message=f"❌ Download failed: `{error_msg}`")

            idle_count += 1
            if idle_count >= _POLL_IDLE_THRESHOLD and poll_interval < _POLL_INTERVAL_MAX:
                poll_interval = min(poll_interval + 0.5, _POLL_INTERVAL_MAX)

    @staticmethod
    async def _upload_to_rclone(task, download, client, chat_id, start_time):
        file_path = os.path.join(download.dir, download.name)
        upload_start_time = time.time()

        reporter = RcloneProgressReporter(task, task_manager, download.name, upload_start_time)

        def on_process(proc):
            task_manager.register_process(task.task_id, proc)

        success = await rclone.upload(
            file_path, RCLONE_DESTINATION,
            progress_callback=reporter,
            cancel_event=task.cancel_event,
            on_process_started=on_process,
        )

        if task.cancel_event.is_set():
            return TaskResult(success=False, message=f"❌ Upload cancelled: `{download.name}`")

        if success:
            remote_path = f"{RCLONE_DESTINATION.rstrip('/')}/{download.name}"
            link = await rclone.get_link(remote_path)
            elapsed = get_time_elapsed(start_time)
            msg = (
                f"✅ **Successfully Mirrored!**\n"
                f"**Name:** `{download.name}`\n"
                f"**Size:** `{download.total_length_string()}`\n"
                f"**Elapsed:** `{elapsed}`\n"
            )
            keyboard = None
            if link:
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("☁️ Cloud Link", url=link)]
                ])
            clean_target(file_path)
            try:
                download.remove(force=True, files=True)
            except Exception as e:
                log.warning(f"Failed to remove aria2 download after upload {download.gid}: {e}")
            task_manager.remove_task(task.task_id)
            return TaskResult(success=True, message=msg, keyboard=keyboard)

        return TaskResult(success=False, message=f"❌ Upload failed for: `{download.name}`")

    @staticmethod
    async def _upload_ytdl_file(tm_task, ytdl_task, client, chat_id, start_time):
        tm_task.status = TaskStatus.UPLOADING
        upload_start_time = time.time()

        reporter = RcloneProgressReporter(tm_task, task_manager, ytdl_task.name, upload_start_time)

        def on_process(proc):
            task_manager.register_process(tm_task.task_id, proc)

        success = await rclone.upload(
            ytdl_task.file_path, RCLONE_DESTINATION,
            progress_callback=reporter,
            cancel_event=tm_task.cancel_event,
            on_process_started=on_process,
        )

        if tm_task.cancel_event.is_set():
            return TaskResult(success=False, message=f"❌ Upload cancelled: `{ytdl_task.name}`")

        if success:
            remote_path = f"{RCLONE_DESTINATION.rstrip('/')}/{os.path.basename(ytdl_task.file_path)}"
            link = await rclone.get_link(remote_path)
            elapsed = get_time_elapsed(ytdl_task.start_time)
            msg = (
                f"✅ **Successfully Downloaded!**\n"
                f"**Name:** `{ytdl_task.name}`\n"
                f"**Size:** `{ytdl_task.total_str}`\n"
                f"**Elapsed:** `{elapsed}`\n"
            )
            keyboard = None
            if link:
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("☁️ Cloud Link", url=link)]
                ])
            clean_target(ytdl_task.file_path)
            task_manager.remove_task(tm_task.task_id)
            return TaskResult(success=True, message=msg, keyboard=keyboard)

        return TaskResult(success=False, message=f"❌ Upload failed for: `{ytdl_task.name}`")
