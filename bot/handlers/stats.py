from pyrogram import Client, filters
from pyrogram.types import Message

from bot.core.stats import stats_tracker
from bot.core.task_manager import task_manager
from bot.utils.auth import authorized_only


@Client.on_message(filters.command("stats") & filters.private)
@authorized_only
async def stats_cmd(client: Client, message: Message):
    s = stats_tracker.get_summary()

    from bot.utils.formatters import get_time_elapsed

    lines = [
        "**📊 Bot Statistics**\n",
        f"**Tasks Created:** `{s['created']}`",
        f"**Completed:** `{s['completed']}`",
        f"**Failed:** `{s['failed']}`",
        f"**Cancelled:** `{s['cancelled']}`",
        f"**Active Now:** `{s['active']}`",
        f"**In-Memory Tasks:** `{task_manager.active_count}`",
        f"**Unique Users:** `{s['unique_users']}`",
        f"**Uptime:** `{get_time_elapsed(s['uptime_seconds'])}`",
    ]

    if s["recent_errors"]:
        lines.append("\n**⚠️ Recent Errors:**")
        for ts, err in s["recent_errors"][-3:]:
            lines.append(f"  `{err[:80]}`")

    await message.reply_text("\n".join(lines))
