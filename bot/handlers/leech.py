import os
import time
import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message
from bot.utils.aria2 import aria2
from bot.utils.formatters import format_aria2_status, create_progress_bar, get_time_elapsed, get_readable_file_size
from bot.utils.splitter import split_file

def format_telegram_status(name, percentage, speed, uploaded, total, eta, start_time=None) -> str:
    bar = create_progress_bar(percentage, 10)
    elapsed = get_time_elapsed(start_time)
    text = (
        f"**Uploading to Telegram:** `{name}`\n"
        f"{bar} {percentage:.1f}%\n"
        f"**Processed:** {uploaded}/{total}\n"
        f"**Size:** {total}\n"
        f"**Speed:** {speed}\n"
        f"**ETA:** {eta}\n"
        f"**Elapsed:** {elapsed}\n"
    )
    return text

from bot.utils.auth import authorized_only

@Client.on_message(filters.command("leech") & filters.private)
@authorized_only
async def leech_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        await message.reply_text("Usage: /leech [url]")
        return

    url = message.command[1]
    msg = await message.reply_text(f"**Adding to Queue:** `{url}`")
    
    download = aria2.add_download(url)
    if not download:
        await msg.edit_text("❌ Failed to add download.")
        return

    last_text = ""
    start_time = time.time()
    
    while True:
        await asyncio.sleep(5)
        dl = aria2.get_download(download.gid)
        
        if dl.has_failed:
            await msg.edit_text(f"❌ Download failed: `{dl.error_message}`")
            try:
                dl.remove(force=True, files=True)
            except:
                pass
            break
            
        if dl.is_complete:
            file_path = os.path.join(dl.dir, dl.name)
            
            await msg.edit_text("✂️ Checking file size for splitting...")
            parts = await split_file(file_path, split_size=1900*1024*1024)
            
            for part in parts:
                upload_start_time = time.time()
                part_name = os.path.basename(part)
                
                initial_upload_text = format_telegram_status(part_name, 0.0, "0B/s", "0B", get_readable_file_size(os.path.getsize(part)), "~", upload_start_time)
                try:
                    await msg.edit_text(initial_upload_text)
                except:
                    pass
                
                last_update_time = 0
                async def progress_callback(current, total):
                    nonlocal last_update_time
                    now = time.time()
                    if now - last_update_time < 3: 
                        return
                    last_update_time = now
                    
                    percentage = current / total * 100
                    elapsed_seconds = now - upload_start_time
                    speed_bytes = current / elapsed_seconds if elapsed_seconds > 0 else 0
                    eta_seconds = (total - current) / speed_bytes if speed_bytes > 0 else 0
                    
                    speed_str = f"{get_readable_file_size(speed_bytes)}/s"
                    eta_str = f"{int(eta_seconds)}s"
                    
                    text = format_telegram_status(part_name, percentage, speed_str, get_readable_file_size(current), get_readable_file_size(total), eta_str, upload_start_time)
                    try:
                        await msg.edit_text(text)
                    except:
                        pass
                        
                await client.send_document(
                    chat_id=message.chat.id,
                    document=part,
                    progress=progress_callback
                )
                
            elapsed = get_time_elapsed(start_time)
            await msg.edit_text(f"**Name:** `{dl.name}`\n**Size:** `{dl.total_length_string()}`\n**Elapsed:** `{elapsed}`\n\n✅ Successfully Leeched!")
            
            from bot.utils.cleanup import clean_target
            for part in parts:
                clean_target(part)
            if len(parts) > 1:
                clean_target(file_path)
            try:
                dl.remove(force=True, files=True)
            except:
                pass
            break
            
        else:
            text = format_aria2_status(dl, start_time)
            if text != last_text:
                try:
                    await msg.edit_text(text)
                    last_text = text
                except Exception:
                    pass
