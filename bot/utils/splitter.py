import os
import asyncio
from bot.utils.logger import log

async def split_file(file_path, split_size=1900*1024*1024):
    file_size = os.path.getsize(file_path)
    if file_size <= split_size:
        return [file_path]
        
    base_name = os.path.basename(file_path)
    dir_name = os.path.dirname(file_path)
    
    parts = []
    log.info(f"Splitting file {file_path} into chunks")
    split_prefix = os.path.join(dir_name, base_name + ".part")
    
    cmd = ["split", "-b", str(split_size), "-d", file_path, split_prefix]
    try:
        proc = await asyncio.create_subprocess_exec(*cmd)
        await proc.wait()
        
        if proc.returncode == 0:
            for file in sorted(os.listdir(dir_name)):
                if file.startswith(base_name + ".part"):
                    parts.append(os.path.join(dir_name, file))
            return parts
    except Exception as e:
        log.error(f"Failed to split file: {e}")
        
    return [file_path]
