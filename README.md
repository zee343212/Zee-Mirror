# Zee-Mirror Bot

A powerful Telegram Mirror Bot built with Pyrogram, Google Drive API v3, Aria2c, yt-dlp, SQLAlchemy, and Redis.

## Setup Instructions

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/Zee-Mirror.git
   cd Zee-Mirror
   ```

2. **Configure Environment Variables:**
   Copy the example environment file and fill in your details:
   ```bash
   cp .env.example .env
   ```

3. **Google Drive Setup:**
   - Create a project in Google Cloud Console.
   - Enable the Google Drive API.
   - Create a Service Account and download the JSON key file.
   - Rename the key file to `service_account.json` and place it in the root of this project.
   - Share your target Google Drive Folder with the Service Account email.
   - Set the `GDRIVE_PARENT_FOLDER_ID` in your `.env`.

4. **Run with Docker Compose:**
   ```bash
   docker-compose up -d --build
   ```

## Stack

- **Python 3.11+**
- **Pyrogram** - Telegram MTProto API Client
- **Google API Client** - Drive API v3
- **Aria2p** - Aria2c RPC client for downloads
- **yt-dlp** - Media extractor and downloader
- **SQLAlchemy + Alembic** - SQLite database management
- **Redis** - Queue and caching
- **Loguru** - Advanced logging
