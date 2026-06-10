from pyrogram import Client, filters
from pyrogram.types import Message

from bot.core.task_executor import TaskExecutor
from bot.utils.auth import authorized_only, rate_limit


@Client.on_message(filters.command("leech") & filters.private)
@authorized_only
@rate_limit
async def leech_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /leech [url]")
        return

    url = message.command[1]
    await message.reply_text(f"✅ **Added to Queue:** `{url}`")

    result = await TaskExecutor.leech(
        url=url,
        user_id=message.from_user.id,
        chat_id=message.chat.id,
        client=client,
    )

    await message.reply_text(result.message, reply_markup=result.keyboard)
