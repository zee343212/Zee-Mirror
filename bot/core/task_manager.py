import asyncio
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict

from bot.database.models import Task as TaskModel
from bot.database.session import SessionLocal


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
    tasks: Dict[str, Task]
    status_messages: dict
    updater_running: bool
    _processes: Dict[str, asyncio.subprocess.Process]
    _sem: asyncio.Semaphore

    def __new__(cls):
        if not cls._instance:
            cls._instance = super().__new__(cls)
            cls._instance.tasks = {}
            cls._instance.status_messages = {}
            cls._instance.updater_running = False
            cls._instance._processes = {}
            max_conc = int(os.getenv("MAX_CONCURRENT", "3"))
            cls._instance._sem = asyncio.Semaphore(max_conc)
            cls._instance._recover_tasks()
        return cls._instance

    def _recover_tasks(self):
        db = SessionLocal()
        try:
            rows = db.query(TaskModel).filter(
                TaskModel.status.in_(["pending", "downloading", "uploading"])
            ).all()
            for row in rows:
                task = Task(
                    task_id=row.task_id,
                    user_id=row.user_id,
                    chat_id=row.chat_id,
                    message_id=row.message_id,
                    url=row.url,
                    status=TaskStatus(row.status),
                    name=row.name or "",
                    progress_text=row.progress_text or "",
                    is_aria2=row.is_aria2 or False,
                    gid=row.gid or "",
                    progress=row.progress or "0%",
                )
                self.tasks[task.task_id] = task

            if rows:
                db.query(TaskModel).filter(
                    TaskModel.status.in_(["downloading", "uploading"])
                ).update({"status": "pending", "progress": "0%"})
                db.commit()
        finally:
            db.close()

    def _save_task(self, task: Task):
        db = SessionLocal()
        try:
            model = db.query(TaskModel).filter(TaskModel.task_id == task.task_id).first()
            if model:
                model.user_id = task.user_id
                model.chat_id = task.chat_id
                model.message_id = task.message_id
                model.url = task.url
                model.status = task.status.value
                model.name = task.name
                model.progress_text = task.progress_text
                model.is_aria2 = task.is_aria2
                model.gid = task.gid
                model.progress = task.progress
            else:
                model = TaskModel(
                    task_id=task.task_id,
                    user_id=task.user_id,
                    chat_id=task.chat_id,
                    message_id=task.message_id,
                    url=task.url,
                    status=task.status.value,
                    name=task.name,
                    progress_text=task.progress_text,
                    is_aria2=task.is_aria2,
                    gid=task.gid,
                    progress=task.progress,
                )
                db.add(model)
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _remove_task_db(self, task_id: str):
        db = SessionLocal()
        try:
            db.query(TaskModel).filter(TaskModel.task_id == task_id).delete()
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    async def start_updater(self):
        if self.updater_running:
            return
        self.updater_running = True
        asyncio.create_task(self._status_updater_loop())

    def get_global_status_text(self, user_id: int | None = None) -> str:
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

        tasks = self.get_user_tasks(user_id) if user_id is not None else self.get_all_tasks()
        for t in tasks:
            if t.task_id not in aria2_gids:
                has_tasks = True
                if t.progress_text:
                    text += f"{t.progress_text}\n\n"
                else:
                    text += (
                        f"**Task:** `{t.name or t.url}`\n"
                        f"**Status:** {t.status.value.upper()}\n"
                        f"**Progress:** {t.progress}\n"
                        f"**ID:** `{t.task_id}`\n\n"
                        f"/cancel {t.task_id}\n\n"
                    )

        return text if has_tasks else "No active tasks."

    async def send_or_update_status_message(self, client, chat_id, user_id: int | None = None):
        text = self.get_global_status_text(user_id=user_id)

        if chat_id in self.status_messages:
            try:
                msg, _ = self.status_messages[chat_id]
                await msg.delete()
            except Exception:
                pass

        msg = await client.send_message(chat_id, text)
        msg.last_text = text
        self.status_messages[chat_id] = (msg, user_id or chat_id)

    async def _status_updater_loop(self):
        from bot.utils.logger import log
        log.info("Starting global status updater loop")
        while True:
            try:
                await asyncio.sleep(1.5)
                if not self.status_messages:
                    continue

                for chat_id, (msg, uid) in list(self.status_messages.items()):
                    text = self.get_global_status_text(user_id=uid)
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

    def cancel_task(self, task_id: str, user_id: int | None = None) -> bool:
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        if user_id is not None and task.user_id != user_id:
            return False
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
