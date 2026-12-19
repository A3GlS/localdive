from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager, suppress
from types import SimpleNamespace
from typing import Any

import pytest

from localdive.hotkeys import HotkeyError
from localdive.interfaces import ModelError
from localdive.session import duplex
from localdive.session.duplex import HISTORY_TURNS, DuplexSession
from localdive.session.events import Event
from localdive.voice.models import ModelInfo
from localdive.voice.setup import VoiceUnavailable


def wait_for(condition: Callable[[], bool], timeout: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.005)
    return condition()


class EventLog:
    def __init__(self, session: DuplexSession) -> None:
        self._events: list[Event] = []
        self._queue = session.bus.subscribe()

    @property
    def events(self) -> list[Event]:
        with suppress(queue.Empty):
            while True:
                self._events.append(self._queue.get_nowait())
        return self._events

    def of(self, event_type: str) -> list[dict[str, Any]]:
        return [event.data for event in self.events if event.type == event_type]

    def statuses(self) -> list[str]:
        return [data["status"] for data in self.of("response.done")]

    def replies(self) -> list[str]:
        return [data["text"] for data in self.of("response.text.done")]

    def state(self) -> dict[str, Any]:
        return self.of("session.state")[-1]


class FakeBackend:
    """Routes everything one way. block holds a run until the test or a cancel lets it end."""

    def __init__(self, route: str = "answer", answer: Iterable[str] = ("Hello", " there.")) -> None:
        self.next_route = route
        self.answer_chunks: tuple[str, ...] = tuple(answer)
        self.calls: list[tuple[str, str, tuple[dict[str, str], ...]]] = []
        self.routing = threading.Event()
        self.routing.set()
        self.block = threading.Event()
        self.block.set()
        self.ignore_cancel = False
        self.run_started = threading.Event()
        self.running = 0
        self.most_at_once = 0
        self.cancels = 0
        self.question: tuple[str, list[str]] | None = None
        self.choices: list[str] = []
        self.result: dict[str, Any] = {"ok": True, "summary": "Clicked Compose", "code": "done"}
        self.on_model: Callable[[dict[str, Any]], None] | None = None

    def preload(self, on_model: Callable[[dict[str, Any]], None]) -> None:
        self.on_model = on_model

    def route(self, text: str, turns: tuple[dict[str, str], ...]) -> str:
        self.routing.wait(2)
        return self.next_route

    def run(
        self,
        text: str,
        route: str,
        turns: tuple[dict[str, str], ...],
        emit: Callable[[str, dict[str, Any]], None],
        confirm: Callable[[str, list[str]], str] | None,
        cancelled: threading.Event,
    ) -> dict[str, Any]:
        self.calls.append((route, text, turns))
        self.confirm = confirm
        self.running += 1
        self.most_at_once = max(self.most_at_once, self.running)
        self.run_started.set()
        try:
            if self.question is not None:
                assert confirm is not None
                self.choices.append(confirm(*self.question))
            while not self.block.wait(0.005):
                if cancelled.is_set() and not self.ignore_cancel:
                    break
            emit("command", {"id": "c1", "kind": "click", "label": "Click Compose", "x": 4, "y": 5})
            emit("pointer", {"x": 4, "y": 5, "label": "Click Compose"})
            emit("result", {"id": "c1", "ok": True})
            return self.result
        finally:
            self.running -= 1

    def answer(
        self, text: str, route: str, turns: tuple[dict[str, str], ...], cancelled: threading.Event
    ) -> Iterator[str]:
        self.calls.append((route, text, turns))
        return iter(self.answer_chunks)

    def cancel(self) -> None:
        self.cancels += 1


class FakeListener:
    def __init__(self, on_event: Callable[[str, Any], None]) -> None:
        self.on_event = on_event
        self.holds: list[bool] = []
        self.muted: list[bool] = []
        self.closed = False

    def hold(self, active: bool) -> None:
        self.holds.append(active)

    def mute(self, muted: bool) -> None:
        self.muted.append(muted)

    def close(self) -> None:
        self.closed = True

    def say(self, text: str, *, rms: float = 0.1, partials: Iterable[str] = ()) -> None:
        """Play what a user said as the events of the real listener."""
        self.on_event("start", rms)
        for partial in partials:
            self.on_event("partial", partial)
        self.on_event("final", text)


class FakeSpeaker:
    """Speaks a sentence at once, or until the test sets finish or stops it."""

    def __init__(self) -> None:
        self.texts: list[str] = []
        self.stops = 0
        self.started = threading.Event()
        self.finish = threading.Event()
        self.finish.set()

    def speak(self, sentences: Iterable[str]) -> None:
        for sentence in sentences:
            self.texts.append(sentence)
            self.started.set()
            self.finish.wait(2)

    def stop(self) -> None:
        self.stops += 1
        self.finish.set()


MODEL = ModelInfo("stt-x", "stt", "Speech model X", "https://x/x.tar.bz2", 5_000_000, None, "MIT")


class FakeVoice:
    """Stands in for VoiceSetup. Errors are raised where the real one would fail."""

    def __init__(self, **errors: Exception) -> None:
        self.errors = errors
        self.models: list[ModelInfo] = []
        self.listener_made: FakeListener | None = None
        self.speaker_made = FakeSpeaker()
        self.gate = threading.Event()
        self.gate.set()
        self.downloads: list[tuple[str, ...]] = []

    def missing(self, parts: tuple[str, ...]) -> list[ModelInfo]:
        self.gate.wait(5)
        if "package" in self.errors:
            raise self.errors["package"]
        return self.models

    def require(self, parts: tuple[str, ...]) -> None:
        if self.models:
            raise VoiceUnavailable("voice_models", "The speech models are missing: X. Run Y.")

    def download(self, parts: tuple[str, ...], on_model: Callable[[dict[str, Any]], None]) -> None:
        self.downloads.append(parts)
        on_model({"role": "listen", "model": "X", "phase": "download", "done": 1, "total": 2})
        self.models = []

    def listener(
        self,
        on_event: Callable[[str, Any], None],
        on_model: Callable[[dict[str, Any]], None],
        hands_free: bool,
    ) -> FakeListener:
        if "listen" in self.errors:
            raise self.errors["listen"]
        on_model({"role": "listen", "model": "X", "phase": "ready", "seconds": 0.1})
        self.listener_made = FakeListener(on_event)
        return self.listener_made

    def speaker(self, on_model: Callable[[dict[str, Any]], None]) -> FakeSpeaker:
        if "reply" in self.errors:
            raise self.errors["reply"]
        return self.speaker_made


@contextmanager
def live(
    backend: FakeBackend | None = None, voice: FakeVoice | None = None, **options: Any
) -> Iterator[tuple[DuplexSession, EventLog, FakeBackend]]:
    backend = backend or FakeBackend()
    if voice is None:
        options = {"listen_mode": "off", "reply_voice": False, **options}
    session = DuplexSession(backend=backend, voice=voice, **options)
    log = EventLog(session)
    session.start()
    try:
        yield session, log, backend
    finally:
        session.stop()


def ready(log: EventLog) -> bool:
    return wait_for(lambda: log.state()["voice"] == "ready")


# Starting


def test_typing_works_while_voice_is_still_loading() -> None:
    voice = FakeVoice()
    voice.gate.clear()
    started = time.monotonic()
    with live(voice=voice) as (session, log, _):
        assert time.monotonic() - started < 0.5
        assert log.state()["voice"] == "loading"
        session.submit_text("What is open?")
        assert wait_for(lambda: log.statuses() == ["completed"])
        assert log.state()["listening"] is False
        voice.gate.set()
        assert ready(log)
        assert log.state()["listening"] is True


def test_missing_voice_package_is_one_notice_and_typing_works() -> None:
    error = VoiceUnavailable("voice_package", "Voice is not installed. Run X.", command="X")
    with live(voice=FakeVoice(package=error)) as (session, log, _):
        assert wait_for(lambda: bool(log.of("notice")))
        assert log.of("notice") == [
            {
                "code": "voice_package",
                "message": "Voice is not installed. Run X.",
                "values": {"command": "X"},
            }
        ]
        assert wait_for(lambda: log.state()["voice"] == "unavailable")
        session.submit_text("Hello")
        assert wait_for(lambda: log.statuses() == ["completed"])


def test_an_unexpected_voice_error_does_not_end_the_session() -> None:
    with live(voice=FakeVoice(package=OSError("libportaudio.so not found"))) as (session, log, _):
        assert wait_for(lambda: bool(log.of("notice")))
        assert "libportaudio.so not found" in log.of("notice")[0]["message"]
        session.submit_text("Hello")
        assert wait_for(lambda: log.statuses() == ["completed"])


def test_missing_models_are_downloaded_after_one_question() -> None:
    voice = FakeVoice()
    voice.models = [MODEL]
    with live(voice=voice) as (session, log, _):
        assert wait_for(lambda: bool(log.of("confirm.request")))
        question = log.of("confirm.request")[0]
        assert "5 MB" in question["prompt"]
        assert (question["code"], question["values"]) == ("voice_download", {"size": "5 MB"})
        assert voice.downloads == []
        session.submit_text("Hello")
        assert wait_for(lambda: log.statuses() == ["completed"])
        session.answer_confirm(question["response_id"], question["options"][0])
        assert ready(log)
        assert voice.downloads == [("listen", "reply")]
        assert [data["phase"] for data in log.of("model")] == ["download", "ready"]


def test_declined_download_says_how_to_get_voice_and_unmuting_asks_again() -> None:
    voice = FakeVoice()
    voice.models = [MODEL]
    with live(voice=voice) as (session, log, _):
        assert wait_for(lambda: bool(log.of("confirm.request")))
        session.answer_confirm(log.of("confirm.request")[0]["response_id"], "Not now")
        assert wait_for(lambda: log.state()["voice"] == "unavailable")
        assert [data["code"] for data in log.of("notice")] == ["voice_models"]
        assert log.state()["mic_muted"] is True
        assert voice.downloads == []
        session.set_mic_muted(False)
        assert wait_for(lambda: len(log.of("confirm.request")) == 2)


def test_without_a_question_missing_models_are_one_notice() -> None:
    voice = FakeVoice()
    voice.models = [MODEL]
    with live(voice=voice, can_ask=False) as (_, log, _backend):
        assert wait_for(lambda: log.state()["voice"] == "unavailable")
        assert "missing: X" in log.of("notice")[0]["message"]
        assert log.of("confirm.request") == []


def test_broken_microphone_keeps_spoken_replies() -> None:
    error = VoiceUnavailable("microphone", "No microphone was found.")
    voice = FakeVoice(listen=error)
    with live(voice=voice) as (session, log, _):
        assert wait_for(lambda: bool(log.of("notice")))
        assert wait_for(lambda: log.state()["reply_voice"])
        session.submit_text("Hello")
        assert wait_for(lambda: voice.speaker_made.texts == ["Hello there."])
        assert log.state()["listening"] is False


def test_broken_speaker_keeps_listening() -> None:
    voice = FakeVoice(reply=VoiceUnavailable("speaker", "No speaker was found."))
    with live(voice=voice) as (_, log, _backend):
        assert ready(log)
        assert log.of("notice")[0]["code"] == "speaker"
        assert log.state()["listening"] is True
        assert log.state()["reply_voice"] is False


def test_a_model_that_does_not_load_is_one_notice_with_its_kind() -> None:
    class Broken(FakeBackend):
        def preload(self, on_model: Callable[[dict[str, Any]], None]) -> None:
            error = ModelError("X is not installed.", "missing", "Run Y.")
            vars(error)["values"] = {"model": "X", "url": "http://z"}
            raise error

    with live(Broken()) as (session, log, _):
        assert wait_for(lambda: bool(log.of("notice")))
        assert log.of("notice") == [
            {
                "code": "model",
                "message": "X is not installed. Run Y.",
                "values": {"kind": "missing", "model": "X", "url": "http://z"},
            }
        ]
        session.submit_text("Hello")
        assert wait_for(lambda: log.statuses() == ["completed"])


def test_model_events_of_the_agent_reach_the_session() -> None:
    with live() as (_, log, backend):
        assert wait_for(lambda: backend.on_model is not None)
        assert backend.on_model is not None
        backend.on_model({"role": "brain", "model": "qwen3.5:4b", "phase": "loading"})
        assert wait_for(
            lambda: (
                log.of("model") == [{"role": "brain", "model": "qwen3.5:4b", "phase": "loading"}]
            )
        )


def test_the_shortcuts_that_work_are_published_with_what_was_replaced() -> None:
    replaced = HotkeyError("hotkey_replaced", key="ctrl+alt+space", new="ctrl+alt+shift+space")
    with live() as (session, log, _):
        session.set_shortcuts(
            {"push_to_talk": "ctrl+alt+shift+space", "text_box": "ctrl+alt+l", "stop": "escape"},
            [replaced],
        )
        assert wait_for(lambda: bool(log.of("notice")))
        assert log.of("shortcuts") == [
            {
                "push_to_talk": "ctrl+alt+shift+space",
                "text_box": "ctrl+alt+l",
                "stop": "escape",
            }
        ]
        assert log.of("notice") == [
            {
                "code": "hotkey_replaced",
                "message": str(replaced),
                "values": {"key": "ctrl+alt+space", "new": "ctrl+alt+shift+space"},
            }
        ]


# Requests and their context


def test_typed_request_shows_its_commands_and_summary() -> None:
    with live(FakeBackend(route="act")) as (session, log, _):
        session.submit_text("Click Compose")
        assert wait_for(lambda: log.statuses() == ["completed"])
        assert log.of("input_text")[0]["text"] == "Click Compose"
        assert log.of("response.created")[0]["route"] == "act"
        assert log.of("computer.commands")[0]["commands"][0]["label"] == "Click Compose"
        assert log.of("pointer.show") == [{"x": 4, "y": 5, "label": "Click Compose"}]
        assert log.of("computer.command.results")[0]["results"] == [{"id": "c1", "ok": True}]
        assert log.replies() == ["Clicked Compose"]


@pytest.mark.parametrize("route", ["answer", "act"])
def test_the_state_tells_a_request_that_is_worked_on_from_a_fixed_phrase(route: str) -> None:
    backend = FakeBackend(route)
    backend.routing.clear()
    with live(backend) as (session, log, _):
        session.submit_text("clear")
        assert wait_for(lambda: log.of("drawings.clear") != [])
        assert log.state()["thinking"] is False
        session.submit_text("Open the settings")
        assert wait_for(lambda: log.state()["thinking"])
        backend.routing.set()
        assert wait_for(lambda: log.statuses() == ["completed"])
        order = [
            event.data["thinking"] if event.type == "session.state" else event.type
            for event in log.events
            if event.type in {"session.state", "response.text.delta", "computer.commands"}
        ]
        # It ends with the first word, or before the first action.
        ends = [False, "computer.commands"] if route == "act" else ["response.text.delta", False]
        first = order.index(True)
        assert order[first + 1 : first + 3] == ends
        assert True not in order[first + 1 :]


def test_a_request_that_waits_for_a_stopped_task_counts_as_worked_on() -> None:
    backend = FakeBackend("act")
    backend.block.clear()
    backend.ignore_cancel = True
    with live(backend) as (session, log, _):
        session.submit_text("Open the mail")
        assert wait_for(lambda: log.state()["acting"])
        session.submit_text("Open the calendar")
        assert wait_for(lambda: log.state()["thinking"])
        assert log.state()["acting"] is False
        session.submit_text("stop")
        assert wait_for(lambda: not log.state()["thinking"])
        assert backend.running == 1
        backend.block.set()


def test_the_agent_gets_the_request_as_it_was_said_and_the_context_apart() -> None:
    with live(FakeBackend(answer=("First answer.",))) as (session, log, backend):
        session.submit_text("First question")
        assert wait_for(lambda: len(log.statuses()) == 1)
        backend.next_route = "act"
        session.submit_text("Click the second one")
        assert wait_for(lambda: len(log.statuses()) == 2)
        assert backend.calls == [
            ("answer", "First question", ()),
            (
                "act",
                "Click the second one",
                ({"request": "First question", "response": "First answer.", "route": "answer"},),
            ),
        ]


def test_history_is_bounded() -> None:
    with live() as (session, log, backend):
        for index in range(HISTORY_TURNS + 3):
            session.submit_text(f"Question {index}")
            assert wait_for(lambda count=index + 1: len(log.statuses()) == count)
        turns = backend.calls[-1][2]
        assert len(turns) == HISTORY_TURNS
        assert turns[-1]["request"] == f"Question {HISTORY_TURNS + 1}"


def test_correction_replaces_the_running_task() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    with live(backend) as (session, log, _):
        session.submit_text("Click the first link")
        assert backend.run_started.wait(1)
        session.submit_text("No, the other one")
        assert wait_for(lambda: len(backend.calls) == 2)
        assert backend.cancels == 1
        route, text, turns = backend.calls[1]
        assert (route, text) == ("act", "No, the other one")
        assert turns[-1]["request"] == "Click the first link"
        assert "before it was finished" in turns[-1]["response"]
        backend.block.set()
        assert wait_for(lambda: log.statuses() == ["cancelled", "completed"])


def test_a_second_correction_replaces_the_first_one() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    backend.ignore_cancel = True
    with live(backend) as (session, log, _):
        session.submit_text("Click the first link")
        assert backend.run_started.wait(1)
        session.submit_text("No, the second one")
        session.submit_text("No, the third one")
        assert wait_for(lambda: log.statuses() == ["cancelled"])
        backend.block.set()
        assert wait_for(lambda: log.statuses() == ["cancelled", "completed"])
        assert [call[1] for call in backend.calls] == ["Click the first link", "No, the third one"]
        assert [turn["request"] for turn in backend.calls[1][2]] == [
            "Click the first link",
            "No, the second one",
        ]


def test_a_plain_no_stops_what_is_happening() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    with live(backend) as (session, log, _):
        session.submit_text("Open the mail")
        assert backend.run_started.wait(1)
        session.submit_text("Hayır")
        assert wait_for(lambda: log.statuses() == ["cancelled"])
        time.sleep(0.03)
        assert len(backend.calls) == 1


def test_follow_up_waits_for_the_running_task() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    with live(backend) as (session, log, _):
        session.submit_text("Open the mail")
        assert backend.run_started.wait(1)
        session.submit_text("Then open the first message")
        time.sleep(0.05)
        assert [call[1] for call in backend.calls] == ["Open the mail"]
        backend.block.set()
        assert wait_for(lambda: log.statuses() == ["completed", "completed"])
        assert [call[1] for call in backend.calls] == [
            "Open the mail",
            "Then open the first message",
        ]


def test_stop_ends_the_running_task_and_everything_that_waits() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    with live(backend) as (session, log, _):
        session.submit_text("Open the mail")
        assert backend.run_started.wait(1)
        session.submit_text("Then open the first message")
        session.submit_text("Stop!")
        assert wait_for(lambda: log.statuses() == ["cancelled"])
        time.sleep(0.05)
        assert backend.cancels == 1
        assert len(backend.calls) == 1
        assert log.of("computer.commands") == []


def test_stop_while_idle_is_not_a_request() -> None:
    with live() as (session, log, backend):
        session.submit_text("stop")
        session.submit_text("Hello")
        assert wait_for(lambda: log.statuses() == ["completed"])
        assert [call[1] for call in backend.calls] == ["Hello"]


def test_clear_removes_the_drawings_and_leaves_the_task_alone() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    with live(backend) as (session, log, _):
        session.submit_text("Draft a reply")
        assert backend.run_started.wait(1)
        session.submit_text("Clear")
        assert wait_for(lambda: log.of("drawings.clear") == [{}])
        assert backend.cancels == 0
        backend.block.set()
        assert wait_for(lambda: log.statuses() == ["completed"])


def test_start_over_empties_the_conversation() -> None:
    with live() as (session, log, backend):
        session.submit_text("First question")
        assert wait_for(lambda: len(log.statuses()) == 1)
        session.submit_text("Baştan başla")
        session.submit_text("Second question")
        assert wait_for(lambda: len(log.statuses()) == 2)
        assert backend.calls[1] == ("answer", "Second question", ())
        assert log.of("drawings.clear") == [{}]


def test_cancel_is_immediate_and_the_next_task_waits_for_the_old_one_to_end() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    backend.ignore_cancel = True
    with live(backend) as (session, log, _):
        session.submit_text("A slow task")
        assert backend.run_started.wait(1)
        asked = time.monotonic()
        session.cancel()
        assert wait_for(lambda: log.statuses() == ["cancelled"])
        assert time.monotonic() - asked < 0.3
        assert log.state()["acting"] is False
        session.submit_text("The next task")
        time.sleep(0.05)
        assert len(backend.calls) == 1
        backend.block.set()
        assert wait_for(lambda: log.statuses() == ["cancelled", "completed"])
        assert backend.most_at_once == 1
        assert len(log.of("computer.commands")) == 1


def test_failed_request_says_why_and_the_session_goes_on() -> None:
    class Flaky(FakeBackend):
        def route(self, text: str, turns: tuple[dict[str, str], ...]) -> str:
            if text == "Fail once":
                raise ModelError("The model server is off.", "unreachable", "Start Ollama.")
            return super().route(text, turns)

    with live(Flaky()) as (session, log, _):
        session.submit_text("Fail once")
        assert wait_for(lambda: log.statuses() == ["failed"])
        assert log.replies() == ["The model server is off. Start Ollama."]
        session.submit_text("Try again")
        assert wait_for(lambda: log.statuses() == ["failed", "completed"])


def test_failed_task_shows_the_reason_and_the_fix() -> None:
    backend = FakeBackend(route="act")
    backend.result = {
        "ok": False,
        "summary": "There is no Back button.",
        "reason": "Visible: Next, Cancel.",
        "fix": "Use a name that is on the screen.",
        "code": "not_found",
    }
    with live(backend) as (session, log, _):
        session.submit_text("Click Back")
        assert wait_for(lambda: log.statuses() == ["failed"])
        assert log.replies() == [
            "There is no Back button. Visible: Next, Cancel. Use a name that is on the screen."
        ]


@pytest.mark.parametrize(
    ("code", "status"),
    [("needs_user", "asked"), ("declined", "cancelled"), ("stopped", "cancelled")],
)
def test_the_end_of_a_task_says_whose_turn_it_is(code: str, status: str) -> None:
    backend = FakeBackend(route="act")
    backend.result = {"ok": False, "summary": "Which of the two?", "code": code}
    with live(backend) as (session, log, _):
        session.submit_text("Click Save")
        assert wait_for(lambda: log.statuses() == [status])
        assert log.replies() == ["Which of the two?"]


def test_a_question_back_to_the_user_is_marked_as_one() -> None:
    with live(FakeBackend(route="ask", answer=("Which window?",))) as (session, log, _):
        session.submit_text("Close it")
        assert wait_for(lambda: log.statuses() == ["asked"])
        assert log.replies() == ["Which window?"]


@pytest.mark.parametrize(("said", "choice"), [("Evet", "Allow"), ("no", "Deny")])
def test_a_confirmation_can_be_typed(said: str, choice: str) -> None:
    backend = FakeBackend(route="act")
    backend.question = ("Delete the file?", ["Allow", "Deny"])
    with live(backend) as (session, log, _):
        session.submit_text("Delete it")
        assert wait_for(lambda: bool(log.of("confirm.request")))
        session.submit_text(said)
        assert wait_for(lambda: log.statuses() == ["completed"])
        assert backend.choices == [choice]
        assert len(backend.calls) == 1


def test_a_confirmation_can_be_clicked_and_a_cancel_closes_it() -> None:
    backend = FakeBackend(route="act")
    backend.question = ("Delete the file?", ["Allow", "Deny"])
    with live(backend) as (session, log, _):
        session.submit_text("Delete it")
        assert wait_for(lambda: len(log.of("confirm.request")) == 1)
        session.answer_confirm(log.of("confirm.request")[0]["response_id"], "Allow")
        assert wait_for(lambda: log.statuses() == ["completed"])
        session.submit_text("Delete the next one")
        assert wait_for(lambda: len(log.of("confirm.request")) == 2)
        session.cancel()
        assert wait_for(lambda: log.statuses() == ["completed", "cancelled"])
        assert wait_for(lambda: backend.choices == ["Allow", ""])
        assert wait_for(lambda: len(log.of("confirm.closed")) == 2)
        assert [data["choice"] for data in log.of("confirm.closed")] == ["Allow", ""]


def test_a_yes_from_before_the_question_does_not_confirm_anything(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(duplex, "time", SimpleNamespace(monotonic=lambda: 1.0))
    backend = FakeBackend(route="act")
    backend.question = ("Delete the file?", ["Allow", "Deny"])
    voice = FakeVoice()
    with live(backend, voice, reply_voice=False) as (session, log, _):
        assert ready(log)
        assert voice.listener_made is not None
        voice.listener_made.on_event("start", 0.1)
        session.submit_text("Delete it")
        assert wait_for(lambda: bool(log.of("confirm.request")))
        voice.listener_made.on_event("final", "yes")
        assert wait_for(lambda: log.statuses()[:1] == ["cancelled"])
        # The task learns it up to 0.2 s later, when its question has looked again.
        assert wait_for(lambda: backend.choices[:1] == [""])


def test_nobody_is_asked_when_nobody_can_answer() -> None:
    with live(FakeBackend(route="act"), can_ask=False) as (session, log, backend):
        session.submit_text("Click Compose")
        assert wait_for(lambda: log.statuses() == ["completed"])
        assert backend.confirm is None


def test_a_broken_event_does_not_end_the_session(monkeypatch: pytest.MonkeyPatch) -> None:
    with live() as (session, log, _):
        monkeypatch.setattr(session, "_mute", lambda muted: 1 / 0)
        session.set_mic_muted(True)
        session.submit_text("Hello")
        assert wait_for(lambda: log.statuses() == ["completed"])
        assert log.of("error") == [{"message": "division by zero"}]


# Voice


def test_spoken_request_events_come_in_order() -> None:
    voice = FakeVoice()
    with live(voice=voice, reply_voice=False) as (_, log, backend):
        assert ready(log)
        assert voice.listener_made is not None
        voice.listener_made.say("What is open?", partials=["What", "What is"])
        assert wait_for(lambda: log.statuses() == ["completed"])
        wanted = {
            "input_audio.speech_started",
            "transcript.partial",
            "input_audio.speech_stopped",
            "transcript.final",
            "response.created",
            "response.done",
        }
        assert [event.type for event in log.events if event.type in wanted] == [
            "input_audio.speech_started",
            "transcript.partial",
            "transcript.partial",
            "input_audio.speech_stopped",
            "transcript.final",
            "response.created",
            "response.done",
        ]
        assert backend.calls == [("answer", "What is open?", ())]


def test_noise_without_words_starts_nothing() -> None:
    voice = FakeVoice()
    with live(voice=voice, reply_voice=False) as (_, log, backend):
        assert ready(log)
        assert voice.listener_made is not None
        voice.listener_made.say("")
        assert wait_for(lambda: bool(log.of("input_audio.speech_stopped")))
        time.sleep(0.03)
        assert backend.calls == []


def test_stop_word_ends_the_task_before_the_sentence_is_over() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    voice = FakeVoice()
    with live(backend, voice, reply_voice=False) as (session, log, _):
        assert ready(log)
        session.submit_text("Open the mail")
        assert backend.run_started.wait(1)
        assert voice.listener_made is not None
        voice.listener_made.on_event("start", 0.1)
        voice.listener_made.on_event("partial", "Stop")
        assert wait_for(lambda: log.statuses() == ["cancelled"])


def test_push_to_talk_listens_only_while_the_key_is_down() -> None:
    voice = FakeVoice()
    with live(voice=voice, listen_mode="push_to_talk", reply_voice=False) as (session, log, _):
        assert ready(log)
        assert log.state()["listening"] is False
        session.press()
        assert wait_for(lambda: log.state()["listening"] is True)
        session.release()
        assert wait_for(lambda: log.state()["listening"] is False)
        assert voice.listener_made is not None
        assert voice.listener_made.holds == [True, False]


def test_the_talk_key_tries_again_when_voice_is_missing() -> None:
    voice = FakeVoice(listen=VoiceUnavailable("microphone", "No microphone was found."))
    with live(voice=voice, listen_mode="push_to_talk", reply_voice=False) as (session, log, _):
        assert wait_for(lambda: log.state()["voice"] == "unavailable")
        del voice.errors["listen"]
        session.press()
        assert wait_for(lambda: log.state()["listening"] is True)
        assert voice.listener_made is not None
        assert voice.listener_made.holds == [True]


def test_a_lost_microphone_is_one_notice_and_its_return_is_visible() -> None:
    voice = FakeVoice()
    with live(voice=voice, reply_voice=False) as (_, log, _backend):
        assert ready(log)
        assert voice.listener_made is not None
        voice.listener_made.on_event("microphone", "Device unavailable")
        assert wait_for(lambda: log.state()["listening"] is False)
        assert log.of("notice")[0]["code"] == "microphone"
        assert "Device unavailable" in log.of("notice")[0]["message"]
        voice.listener_made.on_event("microphone", "")
        assert wait_for(lambda: log.state()["listening"] is True)


def test_muting_closes_the_microphone() -> None:
    voice = FakeVoice()
    with live(voice=voice, reply_voice=False) as (session, log, _):
        assert ready(log)
        session.set_mic_muted(True)
        assert wait_for(lambda: log.state()["listening"] is False)
        assert voice.listener_made is not None
        assert wait_for(lambda: voice.listener_made.muted == [True])


@contextmanager
def speaking(
    answer: str, barge_in: str = "auto"
) -> Iterator[tuple[DuplexSession, EventLog, FakeBackend, FakeVoice, FakeListener]]:
    """A session in the middle of a spoken reply."""
    voice = FakeVoice()
    voice.speaker_made.finish.clear()
    with live(FakeBackend(answer=(answer,)), voice, barge_in=barge_in) as (session, log, backend):
        assert ready(log)
        session.submit_text("Help")
        assert voice.speaker_made.started.wait(1)
        assert voice.listener_made is not None
        yield session, log, backend, voice, voice.listener_made
        voice.speaker_made.finish.set()


def test_talking_over_a_reply_stops_it_and_starts_the_new_request() -> None:
    with speaking("A long reply about the weather.") as (_, log, backend, voice, listener):
        listener.on_event("start", 0.1)
        listener.on_event("partial", "open the")
        assert wait_for(lambda: voice.speaker_made.stops == 1)
        assert log.of("response.audio.stopped")[0]["reason"] == "interrupted"
        listener.on_event("final", "open the mail")
        assert wait_for(lambda: len(backend.calls) == 2)
        assert backend.calls[1][1] == "open the mail"
        assert log.statuses()[0] == "completed"


def test_its_own_voice_neither_interrupts_nor_starts_a_request() -> None:
    with speaking("Click the blue button on the left.") as (_, log, backend, voice, listener):
        listener.say(
            "Click the blue button on the left",
            rms=0.02,
            partials=["Click", "Click the blue", "Click the blue button"],
        )
        time.sleep(0.05)
        assert voice.speaker_made.stops == 0
        assert log.of("transcript.final") == []
        assert log.of("input_audio.speech_started") == []
        assert len(backend.calls) == 1


def test_a_stop_word_after_its_own_voice_stops_the_reply() -> None:
    with speaking("Click the blue button on the left.") as (_, log, backend, voice, listener):
        heard = "Click the blue button stop"
        listener.say(heard, partials=[heard])
        assert wait_for(lambda: voice.speaker_made.stops >= 1)
        assert len(backend.calls) == 1


def test_barge_in_off_ignores_what_is_heard_during_a_reply() -> None:
    with speaking("A long reply.", barge_in="off") as (_, log, backend, voice, listener):
        listener.say("open the mail", rms=0.9, partials=["open the mail"])
        time.sleep(0.05)
        assert voice.speaker_made.stops == 0
        assert len(backend.calls) == 1


def test_barge_in_always_reacts_to_the_first_sound() -> None:
    with speaking("A long reply.", barge_in="always") as (_, _log, _backend, voice, listener):
        listener.on_event("start", 0.001)
        assert wait_for(lambda: voice.speaker_made.stops == 1)


def test_reply_waits_until_the_user_has_finished_talking() -> None:
    voice = FakeVoice()
    backend = FakeBackend(route="act")
    backend.block.clear()
    with live(backend, voice) as (session, log, _):
        assert ready(log)
        session.submit_text("Open the mail")
        assert backend.run_started.wait(1)
        assert voice.listener_made is not None
        voice.listener_made.on_event("start", 0.1)
        backend.block.set()
        time.sleep(0.05)
        assert voice.speaker_made.texts == []
        voice.listener_made.on_event("final", "")
        assert wait_for(lambda: voice.speaker_made.texts == ["Clicked Compose"])


def test_turning_voice_replies_off_stops_the_voice() -> None:
    with speaking("A long reply.") as (session, log, _backend, voice, _listener):
        session.set_reply_voice(False)
        assert wait_for(lambda: voice.speaker_made.stops == 1)
        assert wait_for(lambda: log.state()["reply_voice"] is False)


def test_failing_speaker_is_one_notice_and_the_text_stays() -> None:
    class Broken(FakeSpeaker):
        def speak(self, text: str) -> None:
            raise VoiceUnavailable("speaker", "The speaker is gone.")

    voice = FakeVoice()
    voice.speaker_made = Broken()
    with live(voice=voice) as (session, log, _):
        assert ready(log)
        session.submit_text("One")
        assert wait_for(lambda: log.statuses() == ["completed"])
        assert wait_for(lambda: log.state()["reply_voice"] is False)
        session.submit_text("Two")
        assert wait_for(lambda: log.statuses() == ["completed", "completed"])
        assert [data["code"] for data in log.of("notice")] == ["speaker"]


def test_an_answer_is_spoken_sentence_by_sentence_while_it_is_written() -> None:
    voice = FakeVoice()
    backend = FakeBackend(answer=("It is 10:30. Yo", "u have 2.5 hours left.", " Bye"))
    with live(backend, voice) as (session, log, _):
        assert ready(log)
        session.submit_text("How late is it?")
        assert wait_for(lambda: len(voice.speaker_made.texts) == 3)
        assert voice.speaker_made.texts == ["It is 10:30.", "You have 2.5 hours left.", "Bye"]
        assert len(log.of("response.audio.started")) == 1
        assert wait_for(lambda: len(log.of("response.audio.stopped")) == 1)


def test_what_the_agent_says_on_the_way_is_spoken_before_the_result() -> None:
    class Talking(FakeBackend):
        def run(self, text: str, route: str, turns: Any, emit: Any, *rest: Any) -> dict[str, Any]:
            emit("say", {"text": "One moment."})
            return super().run(text, route, turns, emit, *rest)

    voice = FakeVoice()
    with live(Talking(route="act"), voice) as (session, log, _):
        assert ready(log)
        session.submit_text("Open the mail")
        assert wait_for(lambda: voice.speaker_made.texts == ["One moment.", "Clicked Compose"])
        assert log.replies() == ["One moment.\nClicked Compose"]


def test_stop_closes_the_microphone_and_ends_quickly() -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    backend.ignore_cancel = True
    voice = FakeVoice()
    with live(backend, voice) as (session, log, _):
        assert ready(log)
        session.submit_text("A slow task")
        assert backend.run_started.wait(1)
        started = time.monotonic()
        session.stop()
        assert time.monotonic() - started < 1.5
        assert voice.listener_made is not None
        assert voice.listener_made.closed
        backend.block.set()


@pytest.mark.parametrize("source", ["partial", "hotkey"])
def test_stop_discards_the_current_utterance_and_queued_work(source: str) -> None:
    backend = FakeBackend(route="act")
    backend.block.clear()
    backend.ignore_cancel = True
    voice = FakeVoice()
    with live(backend, voice, reply_voice=False) as (session, log, _):
        assert ready(log)
        session.submit_text("Open the mail")
        assert backend.run_started.wait(1)
        session.submit_text("Then open the first message")
        listener = voice.listener_made
        assert listener is not None
        listener.on_event("start", 0.1)
        if source == "partial":
            listener.on_event("partial", "stop")
        else:
            session.cancel()
        listener.on_event("final", "Delete the mail")
        assert wait_for(lambda: log.statuses() == ["cancelled"])
        assert wait_for(lambda: log.state()["stopping"])
        backend.block.set()
        assert wait_for(lambda: not log.state()["stopping"])
        listener.say("Open the calendar")
        assert wait_for(lambda: log.statuses() == ["cancelled", "completed"])
        assert [call[1] for call in backend.calls] == ["Open the mail", "Open the calendar"]
        assert len(log.of("input_audio.speech_stopped")) == 2
        assert backend.cancels == 1


def test_speaker_stop_error_does_not_swallow_a_stop_word(monkeypatch: pytest.MonkeyPatch) -> None:
    def failed() -> None:
        raise OSError("output device detached")

    with speaking("A long reply about the weather.") as (_, log, backend, voice, listener):
        monkeypatch.setattr(voice.speaker_made, "stop", failed)
        listener.say("Delete the mail", partials=["stop"])
        assert wait_for(lambda: bool(log.of("notice")))
        assert wait_for(lambda: log.state()["stopping"])
        assert not log.of("response.audio.stopped")
        voice.speaker_made.finish.set()
        assert wait_for(lambda: not log.state()["stopping"])
        assert log.of("response.audio.stopped")[0]["reason"] == "interrupted"
        assert len(backend.calls) == 1
