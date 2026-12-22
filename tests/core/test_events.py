import logging
from dataclasses import dataclass

from app.core.events import EventBus


@dataclass(frozen=True)
class Ping:
    value: int


@dataclass(frozen=True)
class Pong:
    value: int


async def test_publish_calls_every_handler_of_the_event_type():
    bus = EventBus()
    received = []

    async def first(event):
        received.append(("first", event.value))

    async def second(event):
        received.append(("second", event.value))

    bus.subscribe(Ping, first)
    bus.subscribe(Ping, second)
    await bus.publish(Ping(1))
    await bus.publish(Pong(2))

    assert received == [("first", 1), ("second", 1)]


async def test_failing_handler_is_logged_and_does_not_stop_the_others(caplog):
    bus = EventBus()
    received = []

    async def broken(event):
        raise RuntimeError("boom")

    async def working(event):
        received.append(event.value)

    bus.subscribe(Ping, broken)
    bus.subscribe(Ping, working)
    with caplog.at_level(logging.ERROR):
        await bus.publish(Ping(1))

    assert received == [1]
    assert "boom" in caplog.text


async def test_unsubscribed_handler_is_not_called():
    bus = EventBus()
    received = []

    async def handler(event):
        received.append(event)

    bus.subscribe(Ping, handler)
    bus.unsubscribe(Ping, handler)
    await bus.publish(Ping(1))

    assert received == []
