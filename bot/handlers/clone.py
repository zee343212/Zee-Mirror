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
        
    msg = await message.reply_text(f"**Adding to Queue:** `{message.command[1]}`")
    
    upload_start_time = time.time()
    initial_upload_text = format_rclone_status(name, 0.0, "0B/s", "0B", "~", "~", upload_start_time)
    await msg.edit_text(initial_upload_text)
    
    last_text = ""
    async def rclone_progress(percentage, speed, uploaded, total, eta):
        nonlocal last_text
        text = format_rclone_status(name, percentage, speed, uploaded, total, eta, upload_start_time)
        if text != last_text:
            try:
                await msg.edit_text(text)
                last_text = text
            except Exception:
                pass
                
    dest_path = f"{RCLONE_DESTINATION.rstrip('/')}/{name}"
    success = await rclone.clone(src_path, dest_path, progress_callback=rclone_progress)
    
    if success:
        link = await rclone.get_link(dest_path)
        elapsed = get_time_elapsed(upload_start_time)
        
        msg_text = (
            f"**Name:** `{name}`\n"
            f"**Elapsed:** `{elapsed}`\n"
        )
        
        reply_markup = None
        if link:
            reply_markup = InlineKeyboardMarkup([
                [InlineKeyboardButton("☁️ Cloud Link", url=link)]
            ])
            
        await msg.edit_text(msg_text, reply_markup=reply_markup)
    else:
        await msg.edit_text(f"❌ Clone failed for: `{src_path}`")
