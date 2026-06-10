import pytest
from sqlalchemy import text

from bot.database.models import User
from bot.database.session import get_db, SessionLocal, engine


def test_get_db_commits_on_success():
    with get_db() as db:
        user = User(telegram_id=111, is_authorized=True)
        db.add(user)

    with get_db() as db:
        user = db.query(User).filter(User.telegram_id == 111).first()
        assert user is not None
        assert user.is_authorized is True


def test_get_db_rolls_back_on_exception():
    class TestException(Exception):
        pass

    with pytest.raises(TestException):
        with get_db() as db:
            user = User(telegram_id=222, is_authorized=True)
            db.add(user)
            raise TestException("rollback")

    with get_db() as db:
        user = db.query(User).filter(User.telegram_id == 222).first()
        assert user is None


def test_get_db_closes_on_exit():
    session = SessionLocal()
    try:
        session.add(User(telegram_id=333, is_authorized=True))
        session.commit()
    finally:
        session.close()

    with get_db() as db:
        user = db.query(User).filter(User.telegram_id == 333).first()
        assert user is not None


def test_task_ownership_cancel():
    from bot.core.task_manager import Task, TaskStatus, TaskManager

    TaskManager._instance = None
    tm = TaskManager()

    task1 = Task(task_id="t1", user_id=100, chat_id=1, message_id=1, url="http://a.com")
    task2 = Task(task_id="t2", user_id=200, chat_id=2, message_id=2, url="http://b.com")
    tm.add_task(task1)
    tm.add_task(task2)

    assert tm.cancel_task("t1", user_id=100) is True
    assert tm.cancel_task("t2", user_id=100) is False
    assert tm.cancel_task("t2", user_id=200) is True
    assert tm.cancel_task("nonexistent", user_id=100) is False
    assert tm.cancel_task("nonexistent") is False


def test_get_user_tasks():
    from bot.core.task_manager import Task, TaskStatus, TaskManager

    TaskManager._instance = None
    tm = TaskManager()

    tm.add_task(Task(task_id="a", user_id=1, chat_id=1, message_id=1, url="http://a"))
    tm.add_task(Task(task_id="b", user_id=1, chat_id=1, message_id=2, url="http://b"))
    tm.add_task(Task(task_id="c", user_id=2, chat_id=2, message_id=3, url="http://c"))

    user1_tasks = tm.get_user_tasks(1)
    assert len(user1_tasks) == 2
    assert all(t.user_id == 1 for t in user1_tasks)

    user2_tasks = tm.get_user_tasks(2)
    assert len(user2_tasks) == 1

    user3_tasks = tm.get_user_tasks(3)
    assert len(user3_tasks) == 0
