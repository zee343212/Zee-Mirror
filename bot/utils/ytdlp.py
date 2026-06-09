import yt_dlp
from bot.utils.logger import log

def download_video(url, output_dir="/downloads"):
    ydl_opts = {
        'format': 'bestvideo+bestaudio/best',
        'outtmpl': f'{output_dir}/%(title)s.%(ext)s',
        'noplaylist': True,
        'quiet': True,
        'no_warnings': True,
        'cookiefile': '/app/config/cookies.txt',
    }
    
    try:
        log.info(f"Starting yt-dlp download for: {url}")
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info_dict = ydl.extract_info(url, download=True)
            file_path = ydl.prepare_filename(info_dict)
            log.info(f"yt-dlp download finished: {file_path}")
            return file_path
    except Exception as e:
        log.error(f"yt-dlp download failed: {e}")
        return None
