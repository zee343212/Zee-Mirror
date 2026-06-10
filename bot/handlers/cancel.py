from pyrogram import Client, filters
from pyrogram.types import Message

from bot.utils.aria2 import aria2
from bot.utils.auth import authorized_only, rate_limit
from bot.utils.logger import log


@Client.on_message(filters.command("cancel") & filters.private)
@authorized_only
@rate_limit
async def cancel_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /cancel [gid]")
        return

    gid = message.command[1]
    user_id = message.from_user.id

    from bot.core.task_manager import task_manager
    if task_manager.cancel_task(gid, user_id=user_id):
        await message.reply_text(f"✅ Task `{gid}` cancelled.")
        return

    if not aria2.api:
        await message.reply_text("❌ Task not found and Aria2c RPC is not connected.")
        return

    try:
        download = aria2.get_download(gid)
        if download:
            aria2.api.remove([download], force=True)
            await message.reply_text(f"✅ Aria2 Task `{gid}` cancelled.")
        else:
            await message.reply_text(f"❌ Task `{gid}` not found.")
    except Exception as e:
        log.error(f"Cancel failed for task {gid}: {e}")
        await message.reply_text("❌ Failed to cancel the task.")

@Client.on_message(filters.command("cancel_all") & filters.private)
@authorized_only
@rate_limit
async def cancel_all_cmd(client: Client, message: Message):
    user_id = message.from_user.id
    from bot.core.task_manager import task_manager
    user_tasks = task_manager.get_user_tasks(user_id)

    if not user_tasks:
        await message.reply_text("❌ No active tasks found for you.")
        return

    count = 0
    for t in user_tasks:
        if task_manager.cancel_task(t.task_id, user_id=user_id):
            count += 1

    if aria2.api:
        try:
            aria2_downloads = aria2.api.get_downloads()
            for dl in aria2_downloads:
                try:
                    dl.remove(force=True, files=True)
                    count += 1
                except Exception:
                    pass
        except Exception:
            pass

    await message.reply_text(f"✅ Cancelled {count} task(s).")

