import time
from collections import defaultdict
from typing import Dict


class StatsTracker:
    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self.reset()

    def reset(self):
        self._task_counts: Dict[str, int] = defaultdict(int)
        self._user_counts: Dict[int, int] = defaultdict(int)
        self._start_time = time.time()
        self._errors: list[tuple[float, str]] = []

    def record_task_created(self, user_id: int):
        self._task_counts["created"] += 1
        self._user_counts[user_id] += 1

    def record_task_completed(self):
        self._task_counts["completed"] += 1

    def record_task_failed(self, error: str = ""):
        self._task_counts["failed"] += 1
        if error:
            self._errors.append((time.time(), error))

    def record_task_cancelled(self):
        self._task_counts["cancelled"] += 1

    def record_error(self, error: str):
        self._errors.append((time.time(), error))

    @property
    def total_created(self) -> int:
        return self._task_counts.get("created", 0)

    @property
    def total_completed(self) -> int:
        return self._task_counts.get("completed", 0)

    @property
    def total_failed(self) -> int:
        return self._task_counts.get("failed", 0)

    @property
    def total_cancelled(self) -> int:
        return self._task_counts.get("cancelled", 0)

    @property
    def uptime_seconds(self) -> float:
        return time.time() - self._start_time

    @property
    def unique_users(self) -> int:
        return len(self._user_counts)

    def get_summary(self) -> dict:
        return {
            "created": self.total_created,
            "completed": self.total_completed,
            "failed": self.total_failed,
            "cancelled": self.total_cancelled,
            "active": self.total_created - self.total_completed - self.total_failed - self.total_cancelled,
            "unique_users": self.unique_users,
            "uptime_seconds": self.uptime_seconds,
            "recent_errors": self._errors[-10:],
        }


stats_tracker = StatsTracker()
