import asyncio
import time

from localdive.session.events import Event, EventBus


def test_event_uses_monotonic_time_and_subscribers_receive_every_event() -> None:
    bus = EventBus()
    first = bus.subscribe()
    second = bus.subscribe()
    before = time.monotonic()

    event = Event("input_text", {"item_id": "i1", "text": "hello"})
    bus.publish(event)

    assert before <= event.ts <= time.monotonic()
    assert first.get_nowait() is event
    assert second.get_nowait() is event


def test_async_stream_receives_events_published_from_another_thread() -> None:
    async def consume() -> Event:
        stream = bus.stream()
        pending = asyncio.create_task(anext(stream))
        await asyncio.sleep(0)
        await asyncio.to_thread(bus.publish, Event("session.state", {"listening": True}))
        try:
            return await asyncio.wait_for(pending, 1)
        finally:
            await stream.aclose()

    bus = EventBus()

    event = asyncio.run(consume())

    assert event.type == "session.state"
    assert event.data == {"listening": True}
