import os
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.aria2 import aria2
from bot.utils.rclone import rclone
from bot.config import RCLONE_DESTINATION
from bot.utils.logger import log

@Client.on_message(filters.command("mirror") & filters.private)
async def mirror_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /mirror [url]")
        return

    url = message.command[1]
    msg = await message.reply_text(f"⏳ Adding `{url}` to Aria2c...")
    
    download = aria2.add_download(url)
    if not download:
        await msg.edit_text("❌ Failed to add download to Aria2c.")
        return
        
    await msg.edit_text(f"⬇️ Downloading...\n**GID**: `{download.gid}`")
    
    while True:
        await asyncio.sleep(5)
        dl = aria2.get_download(download.gid)
        if not dl:
            break
            
        if dl.is_complete:
            await msg.edit_text(f"✅ Download complete: `{dl.name}`\n⏳ Uploading to Rclone...")
            
            file_path = os.path.join(dl.dir, dl.name)
            success = await rclone.upload(file_path, RCLONE_DESTINATION)
            
            if success:
                await msg.edit_text(f"🎉 Successfully mirrored: `{dl.name}`")
            else:
                await msg.edit_text(f"❌ Upload failed for: `{dl.name}`")
            break
            
        elif dl.has_failed:
            await msg.edit_text(f"❌ Download failed: `{dl.error_message}`")
            break
