import uuid

from pyrogram import Client, filters
from pyrogram.types import Message

from bot.core.task_manager import Task, TaskStatus, task_manager
from bot.utils.auth import authorized_only, rate_limit
from bot.utils.jd2 import jd2


@Client.on_message(filters.command("jd") & filters.private)
@authorized_only
@rate_limit
async def jd2_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /jd [url]")
        return

    if not jd2.connected:
        if not jd2.connect():
            await message.reply_text(
                "❌ JDownloader2 is not configured or failed to connect. "
                "Check your `JD_EMAIL` and `JD_PASSWORD` in `.env`."
            )
            return

    url = message.command[1]
    msg = await message.reply_text(f"⏳ Sending `{url}` to JDownloader2...")

    task_id = str(uuid.uuid4())
    tm_task = Task(
        task_id=task_id,
        user_id=message.from_user.id,
        chat_id=message.chat.id,
        message_id=msg.id,
        url=url,
        status=TaskStatus.PENDING,
    )
    if task_manager.add_task(tm_task) is None:
        await msg.edit_text("❌ Task queue is full. Try again later.")
        return

    try:
        success = jd2.add_links(url)
    except Exception as e:
        task_manager.remove_task(task_id)
        await message.reply_text(f"❌ JDownloader2 error: {e}")
        return

    if success:
        tm_task.status = TaskStatus.COMPLETE
        await task_manager.update_message(
            msg,
            "✅ Link sent to JDownloader2 LinkGrabber!\n\n"
            "💡 _Because JD2 requires captcha solving and link parsing, "
            "you must check your MyJDownloader Web Interface "
            "for progress and to accept any captchas._",
        )
    else:
        tm_task.status = TaskStatus.FAILED
        await task_manager.update_message(msg, "❌ Failed to send link to JDownloader2.")

    task_manager.remove_task(task_id)
