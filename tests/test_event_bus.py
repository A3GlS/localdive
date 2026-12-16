from localdive.events import EventBus


def test_unsubscribing_twice_keeps_other_handler() -> None:
    bus = EventBus()
    received: list[str] = []
    unsubscribe_first = bus.on("update", lambda **data: received.append("first"))
    bus.on("update", lambda **data: received.append("second"))

    unsubscribe_first()
    unsubscribe_first()
    bus.emit("update")

    assert received == ["second"]


def test_unsubscribing_one_handler_keeps_other_handler() -> None:
    bus = EventBus()
    received: list[str] = []
    bus.on("update", lambda **data: received.append("first"))
    unsubscribe_second = bus.on("update", lambda **data: received.append("second"))

    unsubscribe_second()
    bus.emit("update")

    assert received == ["first"]
