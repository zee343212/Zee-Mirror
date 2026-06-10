from functools import wraps

from pyrogram.types import Message

from bot.config import OWNER_ID
from bot.database.models import User
from bot.database.session import get_db


def authorized_only(func):
    @wraps(func)
    async def wrapper(client, message: Message):
        user_id = message.from_user.id

        if user_id == OWNER_ID:
            return await func(client, message)

        with get_db() as db:
            user = db.query(User).filter(
                User.telegram_id == user_id,
                User.is_authorized.is_(True)
            ).first()

            if not user:
                await message.reply_text("⛔ Kamu tidak memiliki izin menggunakan bot ini.")
                return

        return await func(client, message)
    return wrapper
