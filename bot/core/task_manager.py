import asyncio
import os
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
from enum import Enum


class TaskStatus(Enum):
    PENDING = "pending"
    DOWNLOADING = "downloading"
    UPLOADING = "uploading"
    COMPLETE = "complete"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Task:
    task_id: str
    user_id: int
    chat_id: int
    message_id: int
    url: str
    status: TaskStatus = TaskStatus.PENDING
    cancel_event: asyncio.Event = field(default_factory=asyncio.Event)

    name: str = ""
    progress_text: str = ""
    is_aria2: bool = False
    gid: str = ""
    progress: str = "0%"


class TaskManager:
    _instance = None

    def __new__(cls):
        if not cls._instance:
            cls._instance = super().__new__(cls)
            cls._instance.tasks: Dict[str, Task] = {}
            cls._instance.status_messages = {}
            cls._instance.updater_running = False
            cls._instance._processes: Dict[str, asyncio.subprocess.Process] = {}
            max_conc = int(os.getenv("MAX_CONCURRENT", "3"))
            cls._instance._sem = asyncio.Semaphore(max_conc)
            cls._instance._init_db()
            cls._instance._recover_tasks()
        return cls._instance

    def _init_db(self):
        self._db_path = Path("tasks.db")
        conn = sqlite3.connect(str(self._db_path))
        conn.execute("""CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            chat_id INTEGER NOT NULL,
            message_id INTEGER NOT NULL,
            url TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            name TEXT DEFAULT '',
            progress_text TEXT DEFAULT '',
            is_aria2 INTEGER DEFAULT 0,
            gid TEXT DEFAULT '',
            progress TEXT DEFAULT '0%'
        )""")
        conn.commit()
        conn.close()

    def _recover_tasks(self):
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM tasks WHERE status IN ('pending', 'downloading', 'uploading')"
        ).fetchall()
        for row in rows:
            task = Task(
                task_id=row["task_id"],
                user_id=row["user_id"],
                chat_id=row["chat_id"],
                message_id=row["message_id"],
                url=row["url"],
                status=TaskStatus(row["status"]),
                name=row["name"],
                progress_text=row["progress_text"],
                is_aria2=bool(row["is_aria2"]),
                gid=row["gid"],
                progress=row["progress"],
            )
            self.tasks[task.task_id] = task
        if rows:
            conn.execute(
                "UPDATE tasks SET status = 'pending', progress = '0%' WHERE status IN ('downloading', 'uploading')"
            )
            conn.commit()
        conn.close()

    def _save_task(self, task: Task):
        conn = sqlite3.connect(str(self._db_path))
        conn.execute(
            "INSERT OR REPLACE INTO tasks (task_id, user_id, chat_id, message_id, url, status, name, progress_text, is_aria2, gid, progress) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (task.task_id, task.user_id, task.chat_id, task.message_id, task.url, task.status.value, task.name, task.progress_text, int(task.is_aria2), task.gid, task.progress),
        )
        conn.commit()
        conn.close()

    def _remove_task_db(self, task_id: str):
        conn = sqlite3.connect(str(self._db_path))
        conn.execute("DELETE FROM tasks WHERE task_id = ?", (task_id,))
        conn.commit()
        conn.close()

    async def start_updater(self):
        if self.updater_running:
            return
        self.updater_running = True
        asyncio.create_task(self._status_updater_loop())

    def get_global_status_text(self) -> str:
        from bot.utils.aria2 import aria2
        from bot.utils.formatters import format_aria2_status

        text = "**📊 Active Tasks:**\n\n"
        has_tasks = False
        aria2_gids = []

        if aria2.api:
            try:
                downloads = aria2.api.get_downloads()
                for dl in downloads:
                    has_tasks = True
                    text += format_aria2_status(dl) + "\n\n"
                aria2_gids = [dl.gid for dl in downloads]
            except Exception:
                pass

        for t in self.get_all_tasks():
            if t.task_id not in aria2_gids:
                has_tasks = True
                if t.progress_text:
                    text += f"{t.progress_text}\n\n"
                else:
                    text += f"**Task:** `{t.name or t.url}`\n**Status:** {t.status.value.upper()}\n**Progress:** {t.progress}\n**ID:** `{t.task_id}`\n\n/cancel {t.task_id}\n\n"

        return text if has_tasks else "No active tasks."

    async def send_or_update_status_message(self, client, chat_id):
        text = self.get_global_status_text()

        if chat_id in self.status_messages:
            try:
                await self.status_messages[chat_id].delete()
            except Exception:
                pass

        msg = await client.send_message(chat_id, text)
        msg.last_text = text
        self.status_messages[chat_id] = msg

    async def _status_updater_loop(self):
        from bot.utils.logger import log
        log.info("Starting global status updater loop")
        while True:
            try:
                await asyncio.sleep(1.5)
                if not self.status_messages:
                    continue

                text = self.get_global_status_text()

                for chat_id, msg in list(self.status_messages.items()):
                    last_t = getattr(msg, 'last_text', '')
                    if text != last_t:
                        try:
                            await msg.edit_text(text)
                            msg.last_text = text
                        except Exception as e:
                            if "not modified" not in str(e).lower():
                                log.error(f"Error editing status message: {e}")
            except Exception as e:
                log.error(f"Global updater loop error: {e}")

    async def update_task_progress(self, task_id, text):
        if task_id in self.tasks:
            self.tasks[task_id].progress_text = text
            self._save_task(self.tasks[task_id])

    def add_task(self, task: Task) -> str:
        self.tasks[task.task_id] = task
        self._save_task(task)
        return task.task_id

    def cancel_task(self, task_id: str) -> bool:
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        task.cancel_event.set()
        task.status = TaskStatus.CANCELLED

        if task.is_aria2 and task.gid:
            try:
                from bot.utils.aria2 import aria2
                dl = aria2.get_download(task.gid)
                if dl:
                    dl.remove(force=True, files=True)
            except Exception:
                pass

        if task_id in self._processes:
            try:
                self._processes[task_id].kill()
            except ProcessLookupError:
                pass
            self._processes.pop(task_id, None)

        self._save_task(task)
        return True

    async def update_message(self, msg, text: str):
        try:
            await msg.edit_text(text)
        except Exception:
            pass

    def register_process(self, task_id: str, process: asyncio.subprocess.Process):
        self._processes[task_id] = process

    def get_user_tasks(self, user_id: int) -> list:
        return [t for t in self.tasks.values() if t.user_id == user_id]

    def get_all_tasks(self) -> list:
        return list(self.tasks.values())

    def remove_task(self, task_id: str):
        if task_id in self.tasks:
            self._processes.pop(task_id, None)
            del self.tasks[task_id]
            self._remove_task_db(task_id)

    @property
    def semaphore(self) -> asyncio.Semaphore:
        return self._sem


task_manager = TaskManager()
