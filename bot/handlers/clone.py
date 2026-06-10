import re
import urllib.request

from pyrogram import Client, filters
from pyrogram.types import Message

from bot.core.task_executor import TaskExecutor
from bot.utils.auth import authorized_only, rate_limit


def extract_gdrive_id(url):
    match = re.search(r'/folders/([a-zA-Z0-9-_]+)', url)
    if match:
        return match.group(1)
    match = re.search(r'id=([a-zA-Z0-9-_]+)', url)
    if match:
        return match.group(1)
    match = re.search(r'/d/([a-zA-Z0-9-_]+)', url)
    if match:
        return match.group(1)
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


@Client.on_message(filters.command("clone") & filters.private)
@authorized_only
@rate_limit
async def clone_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /clone [source_remote_path]\nExample: `/clone gdrive:SharedFolder`")
        return

    src_path = message.command[1]
    if src_path.startswith('-'):
        await message.reply_text("❌ Invalid path: argument looks like a flag.")
        return
    await message.reply_text(f"✅ **Added to Queue:** `{src_path}`")

    result = await TaskExecutor.clone(
        src_path=src_path,
        user_id=message.from_user.id,
        chat_id=message.chat.id,
        client=client,
    )

    await message.reply_text(result.message, reply_markup=result.keyboard)
