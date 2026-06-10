import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
API_ID = int(os.getenv("API_ID", "0") or "0")
API_HASH = os.getenv("API_HASH", "")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:////app/data/bot.db")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

DOWNLOAD_DIR = os.getenv("DOWNLOAD_DIR", "/downloads")

ARIA2C_SECRET = os.getenv("ARIA2C_SECRET", "")
ARIA2C_HOST = os.getenv("ARIA2C_HOST", "aria2c")
ARIA2C_PORT = int(os.getenv("ARIA2C_PORT", "6800"))

RCLONE_CONFIG_FILE = os.getenv("RCLONE_CONFIG_FILE", "/app/config/rclone.conf")
RCLONE_DESTINATION = os.getenv("RCLONE_DESTINATION", "gdrive:")

JD_EMAIL = os.getenv("JD_EMAIL", "")
JD_PASSWORD = os.getenv("JD_PASSWORD", "")
JD_DEVICENAME = os.getenv("JD_DEVICENAME", "ZeeMirror")

_CONFIG_ERRORS: list[str] = []


def _check(condition: bool, msg: str) -> None:
    if not condition:
        _CONFIG_ERRORS.append(msg)


def validate_config() -> list[str]:
    _CONFIG_ERRORS.clear()

    _check(bool(BOT_TOKEN), "BOT_TOKEN is missing or empty. Set it in .env")
    _check(API_ID > 0, f"API_ID is invalid ({API_ID}). Must be a positive integer. Set it in .env")
    _check(bool(API_HASH), "API_HASH is missing or empty. Set it in .env")
    _check(OWNER_ID > 0, f"OWNER_ID is invalid ({OWNER_ID}). Must be a positive integer. Set it in .env")

    _check(bool(DATABASE_URL), "DATABASE_URL is empty")
    _check(bool(REDIS_URL), "REDIS_URL is empty")
    _check(bool(ARIA2C_HOST), "ARIA2C_HOST is empty")
    _check(1 <= ARIA2C_PORT <= 65535, f"ARIA2C_PORT is invalid ({ARIA2C_PORT}). Must be 1-65535")

    if BOT_TOKEN and not BOT_TOKEN.count(":") == 1:
        _CONFIG_ERRORS.append("BOT_TOKEN has an unexpected format (expected bot_token:12345 format)")

    return list(_CONFIG_ERRORS)
