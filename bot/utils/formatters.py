import time
from typing import Any


def create_progress_bar(percentage: float, length: int = 10) -> str:
    p = min(max(percentage, 0), 100)
    cFull = int(p // (100 / length))
    p_str = "■" * cFull
    p_str += "□" * (length - cFull)
    return f"[{p_str}]"

def get_time_elapsed(start_time: float | None) -> str:
    if not start_time:
        return "00:00:00"
    elapsed = int(time.time() - start_time)
    hours, remainder = divmod(elapsed, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

def get_readable_file_size(size_in_bytes: float | int | None) -> str:
    if not size_in_bytes:
        return "0B"
    size_in_bytes = float(size_in_bytes)
    units = ["B", "KB", "MB", "GB", "TB"]
    index = 0
    while size_in_bytes >= 1024 and index < len(units) - 1:
        size_in_bytes /= 1024
        index += 1
    return f"{size_in_bytes:.2f} {units[index]}"

def format_aria2_status(dl: Any, start_time: float | None = None) -> str:
    percentage = dl.progress
    bar = create_progress_bar(percentage, 10)

    text = (
        f"**{dl.status.capitalize()}:** `{dl.name}`\n"
        f"{bar} {dl.progress_string()}\n"
        f"**Processed:** {dl.completed_length_string()}/{dl.total_length_string()}\n"
        f"**Size:** {dl.total_length_string()}\n"
        f"**Speed:** {dl.download_speed_string()}\n"
        f"**ETA:** {dl.eta_string()}\n"
    )

    if hasattr(dl, 'is_torrent') and dl.is_torrent:
        text += f"**Seeders:** {dl.num_seeders} | **Peers:** {dl.connections}\n"

    text += f"**Gid:** `{dl.gid}`\n\n/cancel {dl.gid}"

    return text

def format_rclone_status(
    name: str, percentage: float, speed: str, uploaded: str,
    total: str, eta: str, start_time: float | None = None,
) -> str:
    bar = create_progress_bar(percentage, 10)

    text = (
        f"**Uploading:** `{name}`\n"
        f"{bar} {percentage:.1f}%\n"
        f"**Processed:** {uploaded}/{total}\n"
        f"**Size:** {total}\n"
        f"**Speed:** {speed}\n"
        f"**ETA:** {eta}\n"
    )

    return text

def format_telegram_status(
    name: str, percentage: float, speed: str, uploaded: str,
    total: str, eta: str, start_time: float | None = None,
) -> str:
    bar = create_progress_bar(percentage, 10)
    elapsed = get_time_elapsed(start_time)
    return (
        f"**Uploading to Telegram:** `{name}`\n"
        f"{bar} {percentage:.1f}%\n"
        f"**Processed:** {uploaded}/{total}\n"
        f"**Size:** {total}\n"
        f"**Speed:** {speed}\n"
        f"**ETA:** {eta}\n"
        f"**Elapsed:** {elapsed}\n"
    )

def format_ytdl_status(task: Any) -> str:
    bar = create_progress_bar(task.progress_percentage, 10)

    text = (
        f"**{task.status}:** `{task.name}`\n"
        f"{bar} {task.progress_percentage:.1f}%\n"
        f"**Processed:** {task.downloaded_str}/{task.total_str}\n"
        f"**Size:** {task.total_str}\n"
        f"**Speed:** {task.speed_str}\n"
        f"**ETA:** {task.eta_str}\n"
    )

    text += f"**Gid:** `{task.gid}`\n\n/cancel {task.gid}"

    return text

