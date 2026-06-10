import asyncio
import os
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional

from bot.core.stats import stats_tracker
from bot.database.models import Task as TaskModel
from bot.database.session import SessionLocal, update_task_progress_fields
from bot.utils.logger import log

MAX_TASKS = int(os.getenv("MAX_TASKS", "50"))
TASK_STALE_SECONDS = int(os.getenv("TASK_STALE_SECONDS", "86400"))
STATUS_UPDATE_INTERVAL = 1.5
STATUS_MAX_CONSECUTIVE_ERRORS = 5
STATUS_BACKOFF_BASE = 3.0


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
    created_at: float = field(default_factory=time.time)


class TaskManager:
    _instance: Optional["TaskManager"] = None
    _initialized: bool = False

    tasks: Dict[str, Task]
    status_messages: dict
    updater_running: bool
    _processes: Dict[str, asyncio.subprocess.Process]
    _sem: asyncio.Semaphore
    _upload_sem: asyncio.Semaphore

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.tasks = {}
        self.status_messages = {}
        self.updater_running = False
        self._processes = {}
        max_conc = int(os.getenv("MAX_CONCURRENT", "3"))
        max_uploads = int(os.getenv("MAX_UPLOADS", "2"))
        self._sem = asyncio.Semaphore(max_conc)
        self._upload_sem = asyncio.Semaphore(max_uploads)
        self._progress_dirty: set[str] = set()
        self._progress_batch_interval: float = 2.0
        self._last_progress_flush: float = 0.0
        self._status_error_count: int = 0
        self._recover_tasks()

    def _recover_tasks(self):
        db = SessionLocal()
        try:
            rows = db.query(TaskModel).filter(
                TaskModel.status.in_(["pending", "downloading", "uploading"])
            ).all()
            now = time.time()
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

            active_statuses = ["downloading", "uploading"]
            db.query(TaskModel).filter(
                TaskModel.status.in_(active_statuses)
            ).update({"status": "pending", "progress": "0%"}, synchronize_session=False)
            db.commit()

            stale_gids: list[str] = []
            for task_id, task in list(self.tasks.items()):
                if task.is_aria2 and task.gid:
                    from bot.utils.aria2 import aria2
                    if aria2.api:
                        dl = aria2.get_download(task.gid)
                        if dl and (dl.is_complete or dl.has_failed):
                            stale_gids.append(task_id)
                            self.tasks.pop(task_id, None)
                            db.query(TaskModel).filter(TaskModel.task_id == task_id).delete()
                            try:
                                dl.remove(force=True, files=True)
                            except Exception:
                                pass
            if stale_gids:
                db.commit()
                log.info(f"Cleaned up {len(stale_gids)} stale aria2 tasks on startup")

            stale_cutoff = now - TASK_STALE_SECONDS
            stale = db.query(TaskModel).filter(
                TaskModel.status.in_(["pending"]),
                TaskModel.created_at < stale_cutoff,
            )
            stale_count = stale.count()
            if stale_count:
                stale.delete(synchronize_session=False)
                db.commit()
        except Exception:
            db.rollback()
            raise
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
        aria2_gids: list = []

        if aria2.api:
            try:
                downloads = aria2.api.get_downloads()
                for dl in downloads:
                    task = self.tasks.get(dl.gid)
                    if task:
                        if task.status not in (TaskStatus.DOWNLOADING, TaskStatus.PENDING):
                            continue
                    else:
                        if hasattr(dl, 'is_complete') and dl.is_complete:
                            continue
                    has_tasks = True
                    text += format_aria2_status(dl) + "\n\n"
                    aria2_gids.append(dl.gid)
            except Exception:
                pass

        tasks = self.get_user_tasks(user_id) if user_id is not None else self.get_all_tasks()
        for t in tasks:
            if t.status == TaskStatus.CANCELLED:
                continue
            if t.task_id not in aria2_gids:
                has_tasks = True
                if t.progress_text:
                    text += f"{t.progress_text}\n\n"
                else:
                    display_name = t.name or (t.url[:60] + "..." if t.url and len(t.url) > 60 else t.url)
                    text += (
                        f"**Task:** `{display_name}`\n"
                        f"**Status:** {t.status.value.upper()}\n"
                        f"**Progress:** {t.progress}\n"
                        f"**ID:** `{t.task_id}`\n\n"
                        f"/cancel {t.task_id}\n\n"
                    )

        if has_tasks:
            if len(text) > 4000:
                text = text[:3997] + "..."
        else:
            text = "No active tasks."
        return text

    async def send_or_update_status_message(self, client, chat_id, user_id: int | None = None):
        text = self.get_global_status_text(user_id=user_id)

        existing = self.status_messages.get(chat_id)
        if existing:
            msg, _, _ = existing
            try:
                await msg.delete()
            except Exception:
                pass

        msg = await client.send_message(chat_id, text)
        self.status_messages[chat_id] = (msg, user_id or chat_id, text)

    async def _status_updater_loop(self):
        log.info("Starting global status updater loop")
        consecutive_errors = 0
        while True:
            try:
                await asyncio.sleep(STATUS_UPDATE_INTERVAL)
                if not self.status_messages:
                    consecutive_errors = 0
                    continue

                to_remove = []
                for chat_id, (msg, uid, last_text) in list(self.status_messages.items()):
                    text = self.get_global_status_text(user_id=uid)
                    if text == last_text:
                        continue
                    try:
                        await msg.edit_text(text)
                        self.status_messages[chat_id] = (msg, uid, text)
                    except Exception as e:
                        err_str = str(e).lower()
                        if "not modified" in err_str:
                            self.status_messages[chat_id] = (msg, uid, text)
                        elif "message to edit not found" in err_str or "message to delete" in err_str:
                            to_remove.append(chat_id)
                        elif "message_too_long" in err_str:
                            log.warning(f"Status message too long for chat {chat_id}, truncating")
                            self.status_messages[chat_id] = (msg, uid, text[:500])
                        else:
                            self._status_error_count += 1
                            if self._status_error_count <= 3 or self._status_error_count % 10 == 0:
                                log.error(f"Error editing status message: {e}")

                for chat_id in to_remove:
                    self.status_messages.pop(chat_id, None)

                consecutive_errors = 0
            except Exception as e:
                consecutive_errors += 1
                log.error(f"Global updater loop error: {e}")
                if consecutive_errors >= STATUS_MAX_CONSECUTIVE_ERRORS:
                    backoff = STATUS_BACKOFF_BASE * min(consecutive_errors - STATUS_MAX_CONSECUTIVE_ERRORS + 1, 10)
                    log.warning(f"Status updater backing off {backoff}s after {consecutive_errors} errors")
                    await asyncio.sleep(backoff)

    async def update_task_progress(self, task_id: str, text: str) -> None:
        if task_id not in self.tasks:
            return
        self.tasks[task_id].progress_text = text
        self._progress_dirty.add(task_id)
        self._flush_progress_batch()

    def _flush_progress_batch(self) -> None:
        now = time.time()
        if now - self._last_progress_flush < self._progress_batch_interval:
            return
        self._last_progress_flush = now
        for task_id in list(self._progress_dirty):
            task = self.tasks.get(task_id)
            if not task:
                continue
            update_task_progress_fields(
                task_id=task_id,
                progress_text=task.progress_text,
                progress=task.progress,
                status=task.status.value,
            )
        self._progress_dirty.clear()

    def add_task(self, task: Task) -> Optional[str]:
        if len(self.tasks) >= MAX_TASKS:
            return None
        self.tasks[task.task_id] = task
        self._save_task(task)
        stats_tracker.record_task_created(task.user_id)
        return task.task_id

    def cancel_task(self, task_id: str, user_id: int) -> bool:
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        if task.user_id != user_id:
            return False
        task.cancel_event.set()
        task.status = TaskStatus.CANCELLED
        stats_tracker.record_task_cancelled()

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

    def get_user_tasks(self, user_id: int) -> List[Task]:
        return [t for t in self.tasks.values() if t.user_id == user_id]

    def get_all_tasks(self) -> List[Task]:
        return list(self.tasks.values())

    def remove_task(self, task_id: str):
        if task_id in self.tasks:
            self._processes.pop(task_id, None)
            del self.tasks[task_id]
            self._remove_task_db(task_id)

    @property
    def semaphore(self) -> asyncio.Semaphore:
        return self._sem

    @property
    def upload_semaphore(self) -> asyncio.Semaphore:
        return self._upload_sem

    @property
    def active_count(self) -> int:
        return len(self.tasks)


task_manager = TaskManager()
