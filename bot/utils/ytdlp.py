import os
import re
import time
import uuid

import yt_dlp


class YtDlpTask:
    def __init__(self, url):
        self.url = url
        self.gid = str(uuid.uuid4().hex)[:10]
        self.status = "Downloading"
        self.name = "Unknown"
        self.progress_percentage = 0.0
        self.speed_str = "0B/s"
        self.downloaded_str = "0B"
        self.total_str = "0B"
        self.eta_str = "~"
        self.is_complete = False
        self.is_failed = False
        self.error_message = ""
        self.file_path = None
        self.start_time = time.time()

def strip_ansi(text: str) -> str:
    ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
    return ansi_escape.sub('', text)

def extract_and_download(task: YtDlpTask):
    def progress_hook(d):
        if d['status'] == 'downloading':
            task.status = "Downloading"
            if '_percent_str' in d:
                pct = strip_ansi(d['_percent_str']).replace('%', '').strip()
                try:
                    task.progress_percentage = float(pct)
                except ValueError:
                    pass
            if '_speed_str' in d:
                task.speed_str = strip_ansi(d['_speed_str']).strip()
            if '_downloaded_bytes_str' in d:
                task.downloaded_str = strip_ansi(d['_downloaded_bytes_str']).strip()
            if '_total_bytes_str' in d:
                task.total_str = strip_ansi(d['_total_bytes_str']).strip()
            elif '_total_bytes_estimate_str' in d:
                task.total_str = strip_ansi(d['_total_bytes_estimate_str']).strip()
            if '_eta_str' in d:
                task.eta_str = strip_ansi(d['_eta_str']).strip()
            if 'filename' in d:
                task.name = os.path.basename(d['filename'])

        elif d['status'] == 'finished':
            task.status = "Processing"
            task.progress_percentage = 100.0

    ydl_opts = {
        'format': 'bestvideo+bestaudio/best',
        'outtmpl': '/downloads/%(title)s.%(ext)s',
        'noplaylist': True,
        'quiet': True,
        'no_color': True,
        'restrictfilenames': True,
        'progress_hooks': [progress_hook]
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(task.url, download=True)

            final_filename = ydl.prepare_filename(info)
            if 'requested_downloads' in info and len(info['requested_downloads']) > 0:
                final_filename = info['requested_downloads'][0]['filepath']
            elif 'filepath' in info:
                final_filename = info['filepath']

            final_filename = os.path.realpath(os.path.normpath(final_filename))
            if not final_filename.startswith('/downloads/'):
                raise ValueError(f"Path traversal detected: {final_filename}")

            task.file_path = final_filename
            task.name = os.path.basename(final_filename)

            from bot.utils.formatters import get_readable_file_size
            if os.path.exists(task.file_path):
                task.total_str = get_readable_file_size(os.path.getsize(task.file_path))

            task.status = "Completed"
            task.is_complete = True

    except Exception as e:
        task.is_failed = True
        task.error_message = str(e)
        task.status = "Failed"
