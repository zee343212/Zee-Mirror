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

    msg = await message.reply_text(f"**Adding to Queue:** `{url}`")
    
    download = aria2.add_download(url, options=options)
    if not download:
        await msg.edit_text("❌ Failed to add download to Aria2c.")
        return
        
    start_time = time.time()
    last_text = ""
    
    while True:
        await asyncio.sleep(5)
        dl = aria2.get_download(download.gid)
        if not dl:
            break
            
        if dl.is_complete:
            upload_start_time = time.time()
            
            file_path = os.path.join(dl.dir, dl.name)
            
            if do_zip:
                await msg.edit_text("🗜 Zipping file/folder...")
                from bot.utils.archive import create_zip
                zipped_path = await create_zip(file_path)
                if zipped_path:
                    file_path = zipped_path
                    dl.name = os.path.basename(file_path)
                    
            elif do_unzip:
                await msg.edit_text("📂 Extracting archive...")
                from bot.utils.archive import extract_archive
                extracted_path = await extract_archive(file_path)
                if extracted_path:
                    file_path = extracted_path
                    dl.name = os.path.basename(file_path)
            
            initial_upload_text = format_rclone_status(dl.name, 0.0, "0B/s", "0B", dl.total_length_string(), "~", upload_start_time)
            await msg.edit_text(initial_upload_text)
            
            async def rclone_progress(percentage, speed, uploaded, total, eta):
                nonlocal last_text
                text = format_rclone_status(dl.name, percentage, speed, uploaded, total, eta, upload_start_time)
                if text != last_text:
                    try:
                        await msg.edit_text(text)
                        last_text = text
                    except Exception:
                        pass
            
            success = await rclone.upload(file_path, RCLONE_DESTINATION, progress_callback=rclone_progress)
            
            if success:
                remote_path = f"{RCLONE_DESTINATION.rstrip('/')}/{dl.name}"
                link = await rclone.get_link(remote_path)
                elapsed = get_time_elapsed(start_time)
                
                msg_text = (
                    f"**Name:** `{dl.name}`\n"
                    f"**Size:** `{dl.total_length_string()}`\n"
                    f"**Elapsed:** `{elapsed}`\n"
                )
                
                reply_markup = None
                if link:
                    reply_markup = InlineKeyboardMarkup([
                        [InlineKeyboardButton("☁️ Cloud Link", url=link)]
                    ])
                    
                await msg.edit_text(msg_text, reply_markup=reply_markup)
            else:
                await msg.edit_text(f"❌ Upload failed for: `{dl.name}`")
                
            from bot.utils.cleanup import clean_target
            clean_target(file_path)
            try:
                dl.remove(force=True, files=True)
            except:
                pass
            break
            
        elif dl.has_failed:
            await msg.edit_text(f"❌ Download failed: `{dl.error_message}`")
            try:
                dl.remove(force=True, files=True)
            except:
                pass
            break
            
        else:
            text = format_aria2_status(dl, start_time)
            if text != last_text:
                try:
                    await msg.edit_text(text)
                    last_text = text
                except Exception:
                    pass
