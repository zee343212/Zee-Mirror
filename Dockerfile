FROM python:3.11-slim AS builder

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    ffmpeg curl unzip rclone default-jre zip p7zip-full wget \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /app/jd2 && \
    wget -O /app/jd2/JDownloader.jar "http://installer.jdownloader.org/JDownloader.jar"

FROM python:3.11-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    ffmpeg curl unzip rclone default-jre zip p7zip-full \
    && rm -rf /var/lib/apt/lists/*

RUN addgroup --system --gid 1000 appuser && \
    adduser --system --uid 1000 --gid 1000 appuser

COPY --from=builder /app/jd2 /app/jd2

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN chmod +x /app/entrypoint.sh && \
    mkdir -p /app/data /downloads && \
    chown -R appuser:appuser /app/data /downloads /app/jd2

ENV PYTHONPATH=/app

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import sqlite3; sqlite3.connect('/app/data/bot.db').execute('SELECT 1')" || exit 1

USER appuser
ENTRYPOINT ["/app/entrypoint.sh"]
