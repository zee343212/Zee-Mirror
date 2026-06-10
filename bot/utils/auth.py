import os
import time
from collections import defaultdict, deque
from functools import wraps

from pyrogram.types import Message

from bot.config import OWNER_ID
from bot.database.models import User
from bot.database.session import get_db

RATE_LIMIT_MAX = int(os.getenv("RATE_LIMIT_MAX", "10"))
RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW", "60"))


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
                await message.reply_text("⛔ You are not authorized to use this bot.")
                return

        return await func(client, message)
    return wrapper


_rate_limit_buckets: dict[int, deque[float]] = defaultdict(deque)


def rate_limit(func):
    @wraps(func)
    async def wrapper(client, message: Message):
        user_id = message.from_user.id
        if user_id == OWNER_ID:
            return await func(client, message)

        now = time.time()
        bucket = _rate_limit_buckets[user_id]
        cutoff = now - RATE_LIMIT_WINDOW
        while bucket and bucket[0] < cutoff:
            bucket.popleft()

        if len(bucket) >= RATE_LIMIT_MAX:
            retry_after = int(RATE_LIMIT_WINDOW - (now - bucket[0]))
            await message.reply_text(
                f"⏳ Too many requests. Please wait {retry_after}s before retrying."
            )
            return

        bucket.append(now)
        return await func(client, message)
    return wrapper
