from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from bot.config import DATABASE_URL

connect_args = {"check_same_thread": False} if "sqlite" in DATABASE_URL else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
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
