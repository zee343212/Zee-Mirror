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
    if len(message.command) < 2:
        await message.reply_text("Usage: /ytdl [url]")
        return

    url = message.command[1]
    msg = await message.reply_text(f"**Adding to Queue:** `{url}`")
    
    task = YtDlpTask(url)
    
    asyncio.create_task(asyncio.to_thread(extract_and_download, task))
    
    last_text = ""
    while True:
        await asyncio.sleep(5)
        
        if task.is_complete:
            upload_start_time = time.time()
            initial_upload_text = format_rclone_status(task.name, 0.0, "0B/s", "0B", task.total_str, "~", upload_start_time)
            await msg.edit_text(initial_upload_text)
            
            async def rclone_progress(percentage, speed, uploaded, total, eta):
                nonlocal last_text
                text = format_rclone_status(task.name, percentage, speed, uploaded, total, eta, upload_start_time)
                if text != last_text:
                    try:
                        await msg.edit_text(text)
                        last_text = text
                    except Exception:
                        pass
            
            success = await rclone.upload(task.file_path, RCLONE_DESTINATION, progress_callback=rclone_progress)
            
            if success:
                remote_path = f"{RCLONE_DESTINATION.rstrip('/')}/{os.path.basename(task.file_path)}"
                link = await rclone.get_link(remote_path)
                elapsed = get_time_elapsed(task.start_time)
                
                msg_text = (
                    f"**Name:** `{task.name}`\n"
                    f"**Size:** `{task.total_str}`\n"
                    f"**Elapsed:** `{elapsed}`\n"
                )
                
                reply_markup = None
                if link:
                    reply_markup = InlineKeyboardMarkup([
                        [InlineKeyboardButton("☁️ Cloud Link", url=link)]
                    ])
                    
                await msg.edit_text(msg_text, reply_markup=reply_markup)
            else:
                await msg.edit_text(f"❌ Upload failed for: `{task.name}`")
                
            from bot.utils.cleanup import clean_target
            clean_target(task.file_path)
            break
            
        elif task.is_failed:
            await msg.edit_text(f"❌ Download failed: `{task.error_message}`")
            from bot.utils.cleanup import clean_target
            if task.file_path:
                clean_target(task.file_path)
            break
            
        else:
            text = format_ytdl_status(task)
            if text != last_text:
                try:
                    await msg.edit_text(text)
                    last_text = text
                except Exception:
                    pass
