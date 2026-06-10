from bot.core.stats import StatsTracker


def test_stats_tracker_initial_state():
    s = StatsTracker()
    s.reset()
    summary = s.get_summary()
    assert summary["created"] == 0
    assert summary["completed"] == 0
    assert summary["failed"] == 0
    assert summary["cancelled"] == 0
    assert summary["active"] == 0
    assert summary["unique_users"] == 0
    assert summary["uptime_seconds"] >= 0


def test_stats_tracker_records():
    s = StatsTracker()
    s.reset()
    s.record_task_created(user_id=1)
    s.record_task_created(user_id=1)
    s.record_task_created(user_id=2)
    s.record_task_completed()
    s.record_task_failed("some error")
    s.record_task_cancelled()

    summary = s.get_summary()
    assert summary["created"] == 3
    assert summary["completed"] == 1
    assert summary["failed"] == 1
    assert summary["cancelled"] == 1
    assert summary["active"] == 0
    assert summary["unique_users"] == 2


def test_stats_tracker_errors():
    s = StatsTracker()
    s.reset()
    s.record_error("test error 1")
    s.record_error("test error 2")
    summary = s.get_summary()
    assert len(summary["recent_errors"]) == 2
    assert summary["recent_errors"][0][1] == "test error 1"


def test_stats_tracker_singleton():
    s1 = StatsTracker()
    s2 = StatsTracker()
    assert s1 is s2
