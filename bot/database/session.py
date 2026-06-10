import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from bot.config import DATABASE_URL

POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))
MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "20"))
POOL_RECYCLE = int(os.getenv("DB_POOL_RECYCLE", "3600"))

_is_sqlite = "sqlite" in DATABASE_URL

connect_args = {"check_same_thread": False} if _is_sqlite else {}

engine_kwargs = {
    "connect_args": connect_args,
    "pool_pre_ping": True,
}
if not _is_sqlite:
    engine_kwargs["pool_size"] = POOL_SIZE
    engine_kwargs["max_overflow"] = MAX_OVERFLOW
    engine_kwargs["pool_recycle"] = POOL_RECYCLE

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@contextmanager
def get_db():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


db_session = get_db


def get_task_db():
    return get_db()


def update_task_progress_fields(task_id: str, progress_text: str, progress: str, status: str) -> None:
    from bot.database.models import Task as TaskModel
    db = SessionLocal()
    try:
        db.query(TaskModel).filter(TaskModel.task_id == task_id).update({
            "progress_text": progress_text,
            "progress": progress,
            "status": status,
        })
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
