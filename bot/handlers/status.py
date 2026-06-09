from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.aria2 import aria2
from bot.utils.formatters import format_aria2_status

from bot.utils.auth import authorized_only

@Client.on_message(filters.command("status") & filters.private)
@authorized_only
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
        text += format_aria2_status(dl) + "\n\n"
        
    await message.reply_text(text)
