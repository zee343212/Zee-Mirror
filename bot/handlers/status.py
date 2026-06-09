from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.aria2 import aria2

@Client.on_message(filters.command("status") & filters.private)
async def status_cmd(client: Client, message: Message):
    if not aria2.api:
        await message.reply_text("Aria2c RPC is not connected.")
        return
        
    downloads = aria2.api.get_downloads()
    if not downloads:
        await message.reply_text("No active downloads.")
        return
        
    text = "**📊 Active Downloads:**\n\n"
    for dl in downloads:
        text += f"**Name**: `{dl.name}`\n"
        text += f"**Status**: `{dl.status}`\n"
        text += f"**Progress**: `{dl.progress_string()}`\n"
        text += f"**Speed**: `{dl.download_speed_string()}`\n"
        text += f"**GID**: `{dl.gid}`\n\n"
        
    await message.reply_text(text)
