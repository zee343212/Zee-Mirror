import os

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
API_ID = int(os.getenv("API_ID", "0") or "0")
API_HASH = os.getenv("API_HASH", "")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:////app/data/bot.db")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

ARIA2C_SECRET = os.getenv("ARIA2C_SECRET", "")
ARIA2C_HOST = os.getenv("ARIA2C_HOST", "aria2c")
ARIA2C_PORT = int(os.getenv("ARIA2C_PORT", "6800"))

RCLONE_CONFIG_FILE = os.getenv("RCLONE_CONFIG_FILE", "/app/rclone.conf")
RCLONE_DESTINATION = os.getenv("RCLONE_DESTINATION", "gdrive:")

JD_EMAIL = os.getenv("JD_EMAIL", "")
JD_PASSWORD = os.getenv("JD_PASSWORD", "")
JD_DEVICENAME = os.getenv("JD_DEVICENAME", "ZeeMirror")
