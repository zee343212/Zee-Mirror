FROM python:3.11-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    ffmpeg curl unzip rclone default-jre zip p7zip-full wget \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install JDownloader2
RUN mkdir -p /app/jd2 && \
    wget -O /app/jd2/JDownloader.jar "http://installer.jdownloader.org/JDownloader.jar"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /downloads

ENV PYTHONPATH=/app

CMD ["python", "-m", "bot.main"]
