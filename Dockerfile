FROM python:3.11-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    ffmpeg curl unzip rclone default-jre zip p7zip-full wget \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN mkdir -p /app/jd2 && \
    wget -O /app/jd2/JDownloader.jar "http://installer.jdownloader.org/JDownloader.jar"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /downloads

ENV PYTHONPATH=/app

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import sqlite3; sqlite3.connect('/app/data/bot.db').execute('SELECT 1')" || exit 1

CMD ["python", "-m", "bot.main"]
