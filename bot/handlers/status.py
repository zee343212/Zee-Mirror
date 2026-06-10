from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.aria2 import aria2
from bot.utils.formatters import format_aria2_status

from bot.utils.auth import authorized_only

@Client.on_message(filters.command("status") & filters.private)
@authorized_only
async def status_cmd(client: Client, message: Message):
    from bot.core.task_manager import task_manager
    await task_manager.send_or_update_status_message(client, message.chat.id)
