from PySide6.QtCore import QRect

from localdive.overlay import theme
from localdive.overlay.app import FakeSession, OverlayApp
from localdive.overlay.pill import ActionState, Pill
from localdive.overlay.pointer import PointerOverlay


class FakeScreen:
    def name(self) -> str:
        return "screen"

    def geometry(self) -> QRect:
        return QRect(0, 0, 800, 500)

    def devicePixelRatio(self) -> float:
        return 1.0


def make_app(backdrop) -> tuple[OverlayApp, FakeSession]:
    session = FakeSession()
    pill = Pill(backdrop, window=False, palette=theme.Palette.for_mode("dark"))
    pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
    app = OverlayApp(session, pill=pill, pointer=pointer)
    app.start()
    return app, session


def test_scripted_events_drive_every_overlay_surface(qapp, backdrop, pump) -> None:
    theme.set_reduced_motion(True)
    app, session = make_app(backdrop)

    session.emit(
        "session.state",
        listening=True,
        speaking=False,
        acting=False,
        mic_muted=False,
        reply_voice=True,
    )
    session.emit("input_audio.level", rms=0.42)
    session.emit("transcript.partial", item_id="i1", text="click the")
    session.emit("transcript.final", item_id="i1", text="click the Send button")
    session.emit("response.created", response_id="r1", item_id="i1", route="act")
    session.emit("response.text.delta", response_id="r1", delta="Finding Send. ")
    session.emit(
        "computer.commands",
        response_id="r1",
        commands=[{"id": "c1", "kind": "click", "label": "Click Send"}],
    )
    session.emit("pointer.show", x=690, y=80, label="Send")
    session.emit(
        "computer.command.results", response_id="r1", results=[{"id": "c1", "ok": True}]
    )
    session.emit("response.text.done", response_id="r1", text="Clicked Send.")
    session.emit("response.done", response_id="r1", status="completed")
    pump(0.1)

    assert app.pill.state == "listening"
    assert app.pill._mic.level == 0.42
    assert app.pill._transcript.text() == "click the Send button"
    assert app.pill.reply.current_text == "Clicked Send."
    assert app.pill.reply.action_chips["c1"].state is ActionState.DONE
    assert app.pointer.layers[0]._ring is not None

    session.emit("pointer.hide")
    pump(0.05)
    assert app.pointer.layers[0]._ring is None
    app.close()
    theme.set_reduced_motion(None)


def test_controls_call_the_duplex_session(qapp, backdrop, pump) -> None:
    app, session = make_app(backdrop)

    app.pill._field.setText("open settings")
    app.pill._field.returnPressed.emit()
    app.pill._mic.click()
    app.pill._voice.click()
    app.pill.cancel_requested.emit()
    session.emit(
        "confirm.request",
        response_id="r2",
        prompt="Send this message?",
        options=["Allow", "Deny"],
    )
    pump(0.05)
    assert app.pill.reply.confirm is not None
    app.pill.reply.confirm.buttons[0].click()

    assert session.submitted_text == ["open settings"]
    assert session.mic_muted == [True]
    assert session.reply_voice == [False]
    assert session.cancel_count == 1
    assert session.confirm_answers == [("r2", "Allow")]

    app.close()
    assert session.stop_count == 1


def test_fake_session_replays_a_script_in_order(qapp, backdrop, pump) -> None:
    session = FakeSession(
        [
            (0, "transcript.partial", {"item_id": "i1", "text": "hello"}),
            (10, "transcript.final", {"item_id": "i1", "text": "hello world"}),
        ]
    )
    pill = Pill(backdrop, window=False)
    app = OverlayApp(
        session,
        pill=pill,
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
    )
    app.start()
    pump(0.08)

    assert pill._transcript.text() == "hello world"
    assert pill._transcript.property("partial") is False
    app.close()
