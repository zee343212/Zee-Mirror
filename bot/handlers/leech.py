import os
import time
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.aria2 import aria2
from bot.utils.formatters import format_aria2_status, create_progress_bar, get_time_elapsed, get_readable_file_size
from bot.utils.splitter import split_file

def format_telegram_status(name, percentage, speed, uploaded, total, eta, start_time=None) -> str:
    bar = create_progress_bar(percentage, 10)
    elapsed = get_time_elapsed(start_time)
    text = (
        f"**Uploading to Telegram:** `{name}`\n"
        f"{bar} {percentage:.1f}%\n"
        f"**Processed:** {uploaded}/{total}\n"
        f"**Size:** {total}\n"
        f"**Speed:** {speed}\n"
        f"**ETA:** {eta}\n"
        f"**Elapsed:** {elapsed}\n"
    )
    return text

from bot.utils.auth import authorized_only

@Client.on_message(filters.command("leech") & filters.private)
@authorized_only
async def leech_cmd(client: Client, message: Message):
    async with task_manager.semaphore:
        if len(message.command) < 2:
            await message.reply_text("Usage: /leech [url]")
            return

        url = message.command[1]
        msg = await message.reply_text(f"**Adding to Queue:** `{url}`")

        download = aria2.add_download(url)
        if not download:
            await message.reply_text("❌ Failed to add download.")
            return

        msg = await message.reply_text(f"✅ **Added to Queue:** `{url}`")

        from bot.core.task_manager import task_manager, Task, TaskStatus
        task = Task(
            task_id=download.gid,
            user_id=message.from_user.id,
            chat_id=message.chat.id,
            message_id=msg.id,
            url=url,
            status=TaskStatus.DOWNLOADING,
            is_aria2=True,
            gid=download.gid,
        )
        task_manager.add_task(task)
        await task_manager.send_or_update_status_message(client, message.chat.id)

        start_time = time.time()

        while True:
            await asyncio.sleep(1)

            if task.cancel_event.is_set():
                try:
                    dl = aria2.get_download(download.gid)
                    if dl: dl.remove(force=True, files=True)
                except: pass
                await message.reply_text(f"❌ Task cancelled: `{url}`")
                task_manager.remove_task(task.task_id)
                break

            dl = aria2.get_download(download.gid)
            if not dl:
                break

            if dl.has_failed:
                await message.reply_text(f"❌ Download failed for `{url}`: `{dl.error_message}`")
                try:
                    dl.remove(force=True, files=True)
                except:
                    pass
                task_manager.remove_task(task.task_id)
                break

            if dl.is_complete:
                task.status = TaskStatus.UPLOADING
                file_path = os.path.join(dl.dir, dl.name)

                await task_manager.update_task_progress(task.task_id, "**✂️ Checking file size for splitting...**")
                parts = await split_file(file_path, split_size=1900*1024*1024)

                for part in parts:
                    if task.cancel_event.is_set(): break

                    upload_start_time = time.time()
                    part_name = os.path.basename(part)

                    initial_upload_text = format_telegram_status(part_name, 0.0, "0B/s", "0B", get_readable_file_size(os.path.getsize(part)), "~", upload_start_time)
                    await task_manager.update_task_progress(task.task_id, initial_upload_text)

                    class ProgressTracker:
                        def __init__(self):
                            self.last_update_time = 0

                        async def __call__(self, current, total):
                            if task.cancel_event.is_set():
                                client.stop_transmission()
                                return
                            now = time.time()
                            if now - self.last_update_time < 3:
                                return
                            self.last_update_time = now

                            percentage = current / total * 100 if total > 0 else 0
                            elapsed_seconds = now - upload_start_time
                            speed_bytes = current / elapsed_seconds if elapsed_seconds > 0 else 0
                            eta_seconds = (total - current) / speed_bytes if speed_bytes > 0 else 0

                            speed_str = f"{get_readable_file_size(speed_bytes)}/s"
                            eta_str = f"{int(eta_seconds)}s"

                            text = format_telegram_status(part_name, percentage, speed_str, get_readable_file_size(current), get_readable_file_size(total), eta_str, upload_start_time)
                            await task_manager.update_task_progress(task.task_id, text)

                    tracker = ProgressTracker()
                    try:
                        await client.send_document(
                            chat_id=message.chat.id,
                            document=part,
                            progress=tracker
                        )
                    except Exception as e:
                        pass

                if task.cancel_event.is_set():
                    await message.reply_text(f"❌ Upload cancelled: `{dl.name}`")
                else:
                    task.status = TaskStatus.COMPLETE
                    elapsed = get_time_elapsed(start_time)
                    await message.reply_text(f"✅ **Successfully Leeched!**\n**Name:** `{dl.name}`\n**Size:** `{dl.total_length_string()}`\n**Elapsed:** `{elapsed}`")

                from bot.utils.cleanup import clean_target
                for part in parts:
                    clean_target(part)
                if len(parts) > 1:
                    clean_target(file_path)
                try:
                    dl.remove(force=True, files=True)
                except:
                    pass
                task_manager.remove_task(task.task_id)
                break
