import asyncio
from bot.utils.logger import log

class RcloneWrapper:
    def __init__(self, config_path="/app/config/rclone.conf"):
        self.config_path = config_path

    async def upload(self, source_path, destination="gdrive:"):
        """
        Uploads a file or directory using rclone copy.
        """
        cmd = [
            "rclone", "copy", source_path, destination,
            "--config", self.config_path,
            "-v"
        ]
        
        log.info(f"Starting rclone upload for: {source_path} to {destination}")
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                log.info(f"Rclone upload successful for: {source_path}")
                return True
            else:
                log.error(f"Rclone upload failed for: {source_path}")
                log.error(f"Rclone Error: {stderr.decode()}")
                return False
                
        except Exception as e:
            log.error(f"Exception during rclone upload: {e}")
            return False

rclone = RcloneWrapper()
