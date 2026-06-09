from pyrogram import Client, filters
from pyrogram.types import Message
from bot.config import OWNER_ID
from bot.database.session import get_db
from bot.database.models import User

def is_owner(_, __, message: Message):
    return message.from_user.id == OWNER_ID

owner_filter = filters.create(is_owner)

@Client.on_message(filters.command("auth") & filters.private & owner_filter)
async def auth_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /auth <user_id>")
        return
        
    try:
        user_id = int(message.command[1])
    except ValueError:
        await message.reply_text("❌ Invalid User ID")
        return
        
    db = next(get_db())
    user = db.query(User).filter(User.telegram_id == user_id).first()
    if not user:
        user = User(telegram_id=user_id, is_authorized=True)
        db.add(user)
    else:
        user.is_authorized = True
    
    db.commit()
    await message.reply_text(f"✅ User `{user_id}` has been authorized.")

@Client.on_message(filters.command("revoke") & filters.private & owner_filter)
async def revoke_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /revoke <user_id>")
        return
        
    try:
        user_id = int(message.command[1])
    except ValueError:
        await message.reply_text("❌ Invalid User ID")
        return
        
    db = next(get_db())
    user = db.query(User).filter(User.telegram_id == user_id).first()
    if not user:
        await message.reply_text(f"❌ User `{user_id}` not found in database.")
        return
        
    user.is_authorized = False
    db.commit()
    await message.reply_text(f"✅ User `{user_id}` authorization revoked.")
