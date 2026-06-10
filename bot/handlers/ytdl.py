import os
import time
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.ytdlp import YtDlpTask, extract_and_download
from bot.utils.rclone import rclone
from bot.config import RCLONE_DESTINATION
from bot.utils.logger import log
from bot.utils.formatters import format_ytdl_status, format_rclone_status, get_time_elapsed
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from bot.utils.auth import authorized_only

@Client.on_message(filters.command("ytdl") & filters.private)
@authorized_only
async def ytdl_cmd(client: Client, message: Message):
    async with task_manager.semaphore:
        if len(message.command) < 2:
            await message.reply_text("Usage: /ytdl [url]")
            return

        url = message.command[1]

        ytdl_task = YtDlpTask(url)

        msg = await message.reply_text(f"✅ **Added to Queue:** `{url}`")

        from bot.core.task_manager import task_manager, Task, TaskStatus
        import uuid
        task_id = str(uuid.uuid4())
        ytdl_task.gid = task_id

        tm_task = Task(
            task_id=task_id,
            user_id=message.from_user.id,
            chat_id=message.chat.id,
            message_id=msg.id,
            url=url,
            name=ytdl_task.name,
            status=TaskStatus.DOWNLOADING
        )
        task_manager.add_task(tm_task)
        await task_manager.send_or_update_status_message(client, message.chat.id)

        asyncio.create_task(asyncio.to_thread(extract_and_download, ytdl_task))

        while True:
            await asyncio.sleep(1)

            if ytdl_task.name and tm_task.name != ytdl_task.name:
                tm_task.name = ytdl_task.name

            if tm_task.cancel_event.is_set():
                ytdl_task.is_failed = True
                ytdl_task.error_message = "Cancelled by user"
                await message.reply_text(f"❌ Task cancelled: `{url}`")
                task_manager.remove_task(task_id)
                break

            if ytdl_task.is_complete:
                tm_task.status = TaskStatus.UPLOADING
                upload_start_time = time.time()
                initial_upload_text = format_rclone_status(ytdl_task.name, 0.0, "0B/s", "0B", ytdl_task.total_str, "~", upload_start_time)
                await task_manager.update_task_progress(task_id, initial_upload_text)

                class RcloneProgress:
                    def __init__(self, tsk):
                        self.task = tsk
                    async def __call__(self, percentage, speed, uploaded, total, eta):
                        text = format_rclone_status(ytdl_task.name, percentage, speed, uploaded, total, eta, upload_start_time)
                        await task_manager.update_task_progress(task_id, text)

                def _on_process(proc):
                    task_manager.register_process(task_id, proc)

                progress_callback = RcloneProgress(tm_task)
                success = await rclone.upload(ytdl_task.file_path, RCLONE_DESTINATION, progress_callback=progress_callback, cancel_event=tm_task.cancel_event, on_process_started=_on_process)

                if tm_task.cancel_event.is_set():
                    await message.reply_text(f"❌ Upload cancelled: `{ytdl_task.name}`")
                else:
                    if success:
                        remote_path = f"{RCLONE_DESTINATION.rstrip('/')}/{os.path.basename(ytdl_task.file_path)}"
                        link = await rclone.get_link(remote_path)
                        elapsed = get_time_elapsed(ytdl_task.start_time)

                        msg_text = (
                            f"✅ **Successfully Downloaded!**\n"
                            f"**Name:** `{ytdl_task.name}`\n"
                            f"**Size:** `{ytdl_task.total_str}`\n"
                            f"**Elapsed:** `{elapsed}`\n"
                        )

                        reply_markup = None
                        if link:
                            reply_markup = InlineKeyboardMarkup([
                                [InlineKeyboardButton("☁️ Cloud Link", url=link)]
                            ])

                        await message.reply_text(msg_text, reply_markup=reply_markup)
                    else:
                        await message.reply_text(f"❌ Upload failed for: `{ytdl_task.name}`")

                from bot.utils.cleanup import clean_target
                clean_target(ytdl_task.file_path)
                task_manager.remove_task(task_id)
                break

            elif ytdl_task.is_failed:
                await message.reply_text(f"❌ Download failed for `{ytdl_task.name}`: `{ytdl_task.error_message}`")
                from bot.utils.cleanup import clean_target
                if ytdl_task.file_path:
                    clean_target(ytdl_task.file_path)
                task_manager.remove_task(task_id)
                break

            else:
                text = format_ytdl_status(ytdl_task)
                text += f"\n\n/cancel {task_id}"
                await task_manager.update_task_progress(task_id, text)
