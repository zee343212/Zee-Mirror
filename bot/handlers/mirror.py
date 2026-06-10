import os
import time
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.aria2 import aria2
from bot.utils.rclone import rclone
from bot.config import RCLONE_DESTINATION
from bot.utils.logger import log
from bot.utils.formatters import format_aria2_status, format_rclone_status, get_time_elapsed
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from bot.utils.auth import authorized_only

@Client.on_message(filters.command("mirror") & filters.private)
@authorized_only
async def mirror_cmd(client: Client, message: Message):
    async with task_manager.semaphore:
        if len(message.command) < 2:
            await message.reply_text("Usage: /mirror [url] [--zip] [--unzip]")
            return

        args = message.text.split()
        url = args[1]

        do_zip = "--zip" in args
        do_unzip = "--unzip" in args

        options = {}
        if "--select" in args:
            idx = args.index("--select")
            if idx + 1 < len(args):
                options['select-file'] = args[idx+1]

        download = aria2.add_download(url, options=options)
        if not download:
            await message.reply_text("❌ Failed to add download to Aria2c.")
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

            if dl.is_complete:
                task.status = TaskStatus.UPLOADING
                upload_start_time = time.time()

                file_path = os.path.join(dl.dir, dl.name)

                if do_zip:
                    task_manager.update_task_progress(task.task_id, "**🗜 Zipping file/folder...**")
                    from bot.utils.archive import create_zip
                    zipped_path = await create_zip(file_path)
                    if zipped_path:
                        file_path = zipped_path
                        dl.name = os.path.basename(file_path)

                elif do_unzip:
                    task_manager.update_task_progress(task.task_id, "**📂 Extracting archive...**")
                    from bot.utils.archive import extract_archive
                    extracted_path = await extract_archive(file_path)
                    if extracted_path:
                        file_path = extracted_path
                        dl.name = os.path.basename(file_path)

                initial_upload_text = format_rclone_status(dl.name, 0.0, "0B/s", "0B", dl.total_length_string(), "~", upload_start_time)
                await task_manager.update_task_progress(task.task_id, initial_upload_text)

                class RcloneProgress:
                    def __init__(self, tsk):
                        self.task = tsk
                    async def __call__(self, percentage, speed, uploaded, total, eta):
                        text = format_rclone_status(dl.name, percentage, speed, uploaded, total, eta, upload_start_time)
                        await task_manager.update_task_progress(self.task.task_id, text)

                def _on_process(proc):
                    task_manager.register_process(task.task_id, proc)

                progress_callback = RcloneProgress(task)
                success = await rclone.upload(file_path, RCLONE_DESTINATION, progress_callback=progress_callback, cancel_event=task.cancel_event, on_process_started=_on_process)

                if task.cancel_event.is_set():
                    await message.reply_text(f"❌ Upload cancelled: `{dl.name}`")
                else:
                    if success:
                        remote_path = f"{RCLONE_DESTINATION.rstrip('/')}/{dl.name}"
                        link = await rclone.get_link(remote_path)
                        elapsed = get_time_elapsed(start_time)

                        msg_text = (
                            f"✅ **Successfully Mirrored!**\n"
                            f"**Name:** `{dl.name}`\n"
                            f"**Size:** `{dl.total_length_string()}`\n"
                            f"**Elapsed:** `{elapsed}`\n"
                        )

                        reply_markup = None
                        if link:
                            reply_markup = InlineKeyboardMarkup([
                                [InlineKeyboardButton("☁️ Cloud Link", url=link)]
                            ])

                        await message.reply_text(msg_text, reply_markup=reply_markup)
                    else:
                        await message.reply_text(f"❌ Upload failed for: `{dl.name}`")

                from bot.utils.cleanup import clean_target
                clean_target(file_path)
                try:
                    dl.remove(force=True, files=True)
                except:
                    pass
                task_manager.remove_task(task.task_id)
                break

            elif dl.has_failed:
                await message.reply_text(f"❌ Download failed for `{dl.name}`: `{dl.error_message}`")
                try:
                    dl.remove(force=True, files=True)
                except:
                    pass
                task_manager.remove_task(task.task_id)
                break
