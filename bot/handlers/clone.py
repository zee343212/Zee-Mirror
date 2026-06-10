import os
import re
import time
import asyncio
import urllib.request
from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.rclone import rclone
from bot.config import RCLONE_DESTINATION
from bot.utils.formatters import format_rclone_status, get_time_elapsed
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def extract_gdrive_id(url):
    match = re.search(r'/folders/([a-zA-Z0-9-_]+)', url)
    if match: return match.group(1)
    match = re.search(r'id=([a-zA-Z0-9-_]+)', url)
    if match: return match.group(1)
    match = re.search(r'/d/([a-zA-Z0-9-_]+)', url)
    if match: return match.group(1)
    return None

def get_gdrive_name(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        html = urllib.request.urlopen(req).read().decode('utf-8')
        match = re.search(r'<title>(.*?)</title>', html)
        if match:
            return match.group(1).replace(" - Google Drive", "").strip()
    except Exception:
        pass
    return None

from bot.utils.auth import authorized_only

@Client.on_message(filters.command("clone") & filters.private)
@authorized_only
async def clone_cmd(client: Client, message: Message):
    async with task_manager.semaphore:
        if len(message.command) < 2:
            await message.reply_text("Usage: /clone [source_remote_path]\nExample: `/clone gdrive:SharedFolder`")
            return

        src_path = message.command[1]

        if "drive.google.com" in src_path:
            folder_id = extract_gdrive_id(src_path)
            if folder_id:
                remote_name = RCLONE_DESTINATION.split(":")[0]
                src_path = f"{remote_name},root_folder_id={folder_id}:"
                real_name = get_gdrive_name(message.command[1])
                name = real_name if real_name else f"Cloned_{folder_id}"
            else:
                await message.reply_text("❌ Failed to extract Google Drive ID from the link.")
                return
        else:
            name = os.path.basename(src_path) or "Cloned_Folder"

        msg = await message.reply_text(f"✅ **Added to Queue:** `{message.command[1]}`")

        from bot.core.task_manager import task_manager, Task, TaskStatus
        import uuid
        task_id = str(uuid.uuid4())
        tm_task = Task(
            task_id=task_id,
            user_id=message.from_user.id,
            chat_id=message.chat.id,
            message_id=msg.id,
            url=src_path,
            name=name,
            status=TaskStatus.UPLOADING
        )
        task_manager.add_task(tm_task)
        await task_manager.send_or_update_status_message(client, message.chat.id)

        upload_start_time = time.time()
        initial_upload_text = format_rclone_status(name, 0.0, "0B/s", "0B", "~", "~", upload_start_time)
        await task_manager.update_task_progress(task_id, initial_upload_text)

        class RcloneCloneProgress:
            def __init__(self, tsk):
                self.task = tsk
            async def __call__(self, percentage, speed, uploaded, total, eta):
                text = format_rclone_status(name, percentage, speed, uploaded, total, eta, upload_start_time)
                text += f"\n\n/cancel {task_id}"
                await task_manager.update_task_progress(task_id, text)

        def _on_process(proc):
            task_manager.register_process(task_id, proc)

        progress_callback = RcloneCloneProgress(tm_task)
        dest_path = f"{RCLONE_DESTINATION.rstrip('/')}/{name}"
        success = await rclone.clone(src_path, dest_path, progress_callback=progress_callback, cancel_event=tm_task.cancel_event, on_process_started=_on_process)

        if tm_task.cancel_event.is_set():
            await message.reply_text(f"❌ Clone cancelled: `{name}`")
        else:
            if success:
                link = await rclone.get_link(dest_path)
                elapsed = get_time_elapsed(upload_start_time)

                msg_text = (
                    f"✅ **Successfully Cloned!**\n"
                    f"**Name:** `{name}`\n"
                    f"**Elapsed:** `{elapsed}`\n"
                )

                reply_markup = None
                if link:
                    reply_markup = InlineKeyboardMarkup([
                        [InlineKeyboardButton("☁️ Cloud Link", url=link)]
                    ])

                await message.reply_text(msg_text, reply_markup=reply_markup)
            else:
                await message.reply_text(f"❌ Clone failed for: `{src_path}`")

        task_manager.remove_task(task_id)
