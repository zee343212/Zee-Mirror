import pytest

from bot.core.events import Event, EventBus, EventType


@pytest.fixture
def bus():
    return EventBus()


@pytest.mark.asyncio
async def test_subscribe_and_publish(bus):
    received = []

    async def handler(event):
        received.append(event)

    bus.subscribe(EventType.DOWNLOAD_COMPLETE, handler)
    event = Event(EventType.DOWNLOAD_COMPLETE, "task1", {"key": "value"})
    await bus.publish(event)

    assert len(received) == 1
    assert received[0].task_id == "task1"
    assert received[0].data["key"] == "value"


@pytest.mark.asyncio
async def test_unsubscribe(bus):
    received = []

    async def handler(event):
        received.append(event)

    bus.subscribe(EventType.TASK_ERROR, handler)
    bus.unsubscribe(EventType.TASK_ERROR, handler)
    await bus.publish(Event(EventType.TASK_ERROR, "task1"))

    assert len(received) == 0


@pytest.mark.asyncio
async def test_no_subscribers(bus):
    await bus.publish(Event(EventType.TASK_CANCELLED, "task1"))


@pytest.mark.asyncio
async def test_multiple_subscribers(bus):
    received1 = []
    received2 = []

    async def handler1(event):
        received1.append(event)

    async def handler2(event):
        received2.append(event)

    bus.subscribe(EventType.DOWNLOAD_PROGRESS, handler1)
    bus.subscribe(EventType.DOWNLOAD_PROGRESS, handler2)
    await bus.publish(Event(EventType.DOWNLOAD_PROGRESS, "task1"))

    assert len(received1) == 1
    assert len(received2) == 1


def test_clear(bus):
    bus.subscribe(EventType.DOWNLOAD_COMPLETE, lambda e: None)
    bus.clear()
    assert bus._subscribers == {}
