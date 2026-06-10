import os
import sys

import redis.asyncio as aioredis
from pyrogram import Client

from bot.config import API_HASH, API_ID, BOT_TOKEN, DOWNLOAD_DIR, REDIS_URL, validate_config
from bot.utils.logger import log


class MirrorBot(Client):
    def __init__(self):
        super().__init__(
            "zee_mirror",
            api_id=API_ID,
            api_hash=API_HASH,
            bot_token=BOT_TOKEN,
            plugins=dict(root="bot.handlers"),
            workdir="/app/data" if os.path.exists("/app/data") else "./data"
        )
        self.redis = None

    async def start(self):
        log.info("Starting Redis connection...")
        try:
            self.redis = await aioredis.from_url(REDIS_URL, decode_responses=True)
            await self.redis.ping()
            log.info("Connected to Redis successfully.")
        except Exception as e:
            log.warning(f"Failed to connect to Redis (normal during local test without Redis running): {e}")

        log.info("Running database migrations...")
        try:
            from alembic.command import upgrade as alembic_upgrade, stamp as alembic_stamp
            from alembic.config import Config as AlembicConfig
            from bot.database.session import engine
            alembic_cfg = AlembicConfig("alembic.ini")
            try:
                alembic_upgrade(alembic_cfg, "head")
            except Exception as e:
                err_str = str(e)
                if "Can't locate revision" in err_str and "identified by" in err_str:
                    log.warning(f"Stale alembic_version entry detected, resetting: {e}")
                    from sqlalchemy import text as sa_text
                    with engine.connect() as conn:
                        conn.execute(sa_text("DROP TABLE IF EXISTS alembic_version"))
                        conn.commit()
                    alembic_stamp(alembic_cfg, "34d9c1e2a617")
                    alembic_upgrade(alembic_cfg, "head")
                else:
                    raise
            log.info("Database migrations up to date.")
        except Exception as e:
            log.warning(f"Migration error: {e}")

        log.info("Starting Pyrogram Client...")
        await super().start()

        from bot.core.task_manager import task_manager
        await task_manager.start_updater()
        log.info("TaskManager updater started.")

        from pyrogram.types import BotCommand
        await self.set_bot_commands([
            BotCommand("start", "Start the bot"),
            BotCommand("mirror", "Mirror link or magnet (--zip|--unzip|--select)"),
            BotCommand("ytdl", "Download a media link using yt-dlp"),
            BotCommand("leech", "Download and upload directly to Telegram"),
            BotCommand("clone", "Clone a GDrive folder/file (Server-side)"),
            BotCommand("jd", "Download using JDownloader2 engine"),
            BotCommand("status", "Check active downloads"),
            BotCommand("cancel", "Cancel an active download")
        ])
        log.info("Bot commands menu updated.")

        me = await self.get_me()
        log.info(f"Bot started as @{me.username}")

    async def stop(self, *args):
        log.info("Stopping Pyrogram Client...")
        await super().stop()
        if self.redis:
            await self.redis.close()
            log.info("Redis connection closed.")

if __name__ == "__main__":
    config_errors = validate_config()
    if config_errors:
        log.error("Configuration errors detected:")
        for err in config_errors:
            log.error(f"  - {err}")
        log.info("Skipping bot start due to invalid configuration.")
        sys.exit(1)

    if not os.path.isdir(DOWNLOAD_DIR):
        log.warning(f"DOWNLOAD_DIR {DOWNLOAD_DIR} does not exist, creating it")
        try:
            os.makedirs(DOWNLOAD_DIR, exist_ok=True)
        except Exception as e:
            log.error(f"Failed to create DOWNLOAD_DIR {DOWNLOAD_DIR}: {e}")
            sys.exit(1)

    app = MirrorBot()
    app.run()
