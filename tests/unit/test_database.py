import pytest

from bot.database.models import User
from bot.database.session import SessionLocal, get_db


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
    from bot.core.task_manager import Task, TaskManager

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
    assert tm.cancel_task("nonexistent", user_id=999) is False


def test_get_user_tasks():
    from bot.core.task_manager import Task, TaskManager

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


def test_task_limit():
    from bot.core.task_manager import MAX_TASKS, Task, TaskManager

    TaskManager._instance = None
    tm = TaskManager()

    for i in range(MAX_TASKS):
        result = tm.add_task(Task(task_id=f"limit_{i}", user_id=1, chat_id=1, message_id=i, url=f"http://{i}"))
        assert result is not None, f"Expected task {i} to be added"

    overflow = tm.add_task(Task(task_id="overflow", user_id=1, chat_id=1, message_id=999, url="http://overflow"))
    assert overflow is None, "Expected overflow task to be rejected"

    assert tm.active_count == MAX_TASKS


def test_update_task_progress_fields():
    from bot.core.task_manager import Task, TaskManager
    from bot.database.session import update_task_progress_fields

    TaskManager._instance = None
    tm = TaskManager()
    task = Task(task_id="progress_test", user_id=1, chat_id=1, message_id=1, url="http://p")
    tm.add_task(task)

    update_task_progress_fields(
        task_id="progress_test",
        progress_text="**📥 Downloading:** test",
        progress="50%",
        status="downloading",
    )

    with get_db() as db:
        from bot.database.models import Task as TaskModel
        saved = db.query(TaskModel).filter(TaskModel.task_id == "progress_test").first()
        assert saved is not None
        assert saved.progress_text == "**📥 Downloading:** test"
        assert saved.progress == "50%"
        assert saved.status == "downloading"


def test_active_count():
    from bot.core.task_manager import Task, TaskManager

    TaskManager._instance = None
    tm = TaskManager()
    assert tm.active_count == 0

    tm.add_task(Task(task_id="a1", user_id=1, chat_id=1, message_id=1, url="http://a"))
    assert tm.active_count == 1

    tm.remove_task("a1")
    assert tm.active_count == 0


def test_get_all_tasks():
    from bot.core.task_manager import Task, TaskManager

    TaskManager._instance = None
    tm = TaskManager()

    tm.add_task(Task(task_id="x", user_id=1, chat_id=1, message_id=1, url="http://x"))
    tm.add_task(Task(task_id="y", user_id=2, chat_id=2, message_id=2, url="http://y"))

    all_tasks = tm.get_all_tasks()
    assert len(all_tasks) == 2
    assert all_tasks[0].task_id != all_tasks[1].task_id


def test_upload_semaphore():
    from bot.core.task_manager import TaskManager

    TaskManager._instance = None
    tm = TaskManager()
    sem = tm.upload_semaphore
    assert sem is not None
    assert isinstance(sem, type(tm.semaphore))
