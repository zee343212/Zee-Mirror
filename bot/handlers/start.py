from pyrogram import Client, filters
from pyrogram.types import Message

from bot.database.models import User
from bot.database.session import get_db
from bot.utils.logger import log


@Client.on_message(filters.command("start") & filters.private)
async def start_cmd(client: Client, message: Message):
    db = next(get_db())
    try:
        user = db.query(User).filter(User.telegram_id == message.from_user.id).first()
        if not user:
            user = User(telegram_id=message.from_user.id)
            db.add(user)
            db.commit()
            log.info(f"New user registered: {message.from_user.id}")
    finally:
        db.close()

    await message.reply_text(
        "👋 Welcome to Zee-Mirror Bot!\n\n"
        "I can help you mirror files via Aria2c and yt-dlp directly to Google Drive.\n"
        "Currently implemented: Foundation, Database, GDrive/Aria2c setup."
    )
