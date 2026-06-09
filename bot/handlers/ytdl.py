import os
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.ytdlp import download_video
from bot.utils.rclone import rclone
from bot.config import RCLONE_DESTINATION
from bot.utils.logger import log

@Client.on_message(filters.command("ytdl") & filters.private)
async def ytdl_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /ytdl [url]")
        return

    url = message.command[1]
    msg = await message.reply_text(f"⏳ Extracting and downloading media...")
    
    file_path = await asyncio.to_thread(download_video, url)
    
    if not file_path:
        await msg.edit_text("❌ Failed to download media via yt-dlp.")
        return
        
    await msg.edit_text(f"✅ Download complete: `{os.path.basename(file_path)}`\n⏳ Uploading to Rclone...")
    
    success = await rclone.upload(file_path, RCLONE_DESTINATION)
    
    if success:
        await msg.edit_text(f"🎉 Successfully mirrored: `{os.path.basename(file_path)}`")
    else:
        await msg.edit_text(f"❌ Upload failed for: `{os.path.basename(file_path)}`")
