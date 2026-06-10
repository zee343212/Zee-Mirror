from pyrogram import Client, filters
from pyrogram.types import Message

from bot.core.task_executor import TaskExecutor
from bot.utils.auth import authorized_only, rate_limit


@Client.on_message(filters.command("mirror") & filters.private)
@authorized_only
@rate_limit
async def mirror_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /mirror [url] [--zip] [--unzip] [--select n]")
        return

    args = message.text.split()
    url = args[1]

    options: dict[str, bool | str] = {
        "zip": "--zip" in args,
        "unzip": "--unzip" in args,
    }
    if "--select" in args:
        idx = args.index("--select")
        if idx + 1 < len(args):
            val = args[idx + 1]
            if val.isdigit():
                options["select-file"] = val

    await message.reply_text(f"✅ **Added to Queue:** `{url}`")

    result = await TaskExecutor.mirror(
        url=url,
        user_id=message.from_user.id,
        chat_id=message.chat.id,
        client=client,
        options=options,
    )

    await message.reply_text(result.message, reply_markup=result.keyboard)
