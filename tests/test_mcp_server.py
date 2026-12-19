import asyncio
import errno
import json
import socket
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal

import pytest
from mcp import Client, StdioServerParameters
from mcp.types import ElicitResult, ImageContent, TextContent
from PIL import Image

from fake_desktop import Desktop, Pane
from localdive import api, mcp_server
from localdive.a11y.base import NullSource
from localdive.a11y.types import Element, Snapshot
from localdive.agent.result import ConfirmationUnavailable
from localdive.decide.types import Decision, FieldResult
from localdive.interfaces import Point, Shot
from localdive.mcp_server import create_server, parse_address
from localdive.perception.windows import NoWindows, Window


def test_status_tool_output_shape_without_models(monkeypatch: Any) -> None:
    runtime = SimpleNamespace(
        config={},
        stop=SimpleNamespace(stopped=False),
        overlay=None,
        has_voice=lambda: False,
    )
    monkeypatch.setattr(api, "_get_runtime", lambda: runtime)
    server = create_server()

    async def scenario() -> dict[str, Any]:
        async with Client(server) as session:
            return structured(await session.call_tool("status", {}))

    result = asyncio.run(scenario())
    assert set(result) == {"ok", "version", "profile", "stopped", "overlay", "voice"}
    assert isinstance(result["ok"], bool) and result["ok"]
    assert isinstance(result["version"], str)
    assert result["profile"] is None or isinstance(result["profile"], str)
    for field in ("stopped", "overlay", "voice"):
        assert isinstance(result[field], bool)


@pytest.mark.parametrize(
    "address",
    ["0.0.0.0:8765", "192.168.1.5:8765", "127.0.0.1:0", "127.0.0.1:99999"],
)
def test_http_rejects_non_loopback_and_invalid_ports(address: str) -> None:
    with pytest.raises(ValueError):
        mcp_server.main(http=address)


def fake_port_probe(monkeypatch: Any, *, in_use: bool) -> list[tuple[int, tuple[str, int]]]:
    """Answer the port check of main() without a real socket, since another program may hold
    the port on the machine that runs the tests."""
    probed: list[tuple[int, tuple[str, int]]] = []

    class Probe:
        def __init__(self, family: int) -> None:
            self.family = family

        def __enter__(self) -> "Probe":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def connect_ex(self, address: tuple[str, int]) -> int:
            probed.append((self.family, address))
            return 0 if in_use else errno.ECONNREFUSED

    fake = SimpleNamespace(socket=Probe, AF_INET=socket.AF_INET, AF_INET6=socket.AF_INET6)
    monkeypatch.setattr(mcp_server, "socket", fake)
    return probed


def fake_http_server(monkeypatch: Any) -> list[tuple[str, int, str]]:
    calls: list[tuple[str, int, str]] = []

    class FakeServer:
        # SDK 2.x takes host/port on run(), not on the server constructor.
        def run(self, transport: str, *, host: str, port: int) -> None:
            calls.append((host, port, transport))

    def fake_create_server(*, allow_risky: bool) -> FakeServer:
        return FakeServer()

    monkeypatch.setattr(mcp_server, "create_server", fake_create_server)
    return calls


@pytest.mark.parametrize(
    "address,host,family",
    [
        ("127.0.0.1:8765", "127.0.0.1", socket.AF_INET),
        ("localhost:8765", "localhost", socket.AF_INET),
        ("[::1]:8765", "::1", socket.AF_INET6),
    ],
)
def test_http_accepts_loopback(address: str, host: str, family: int, monkeypatch: Any) -> None:
    probed = fake_port_probe(monkeypatch, in_use=False)
    calls = fake_http_server(monkeypatch)

    mcp_server.main(http=address)

    assert probed == [(family, (host, 8765))]
    assert calls == [(host, 8765, "streamable-http")]


def test_http_refuses_a_port_in_use(monkeypatch: Any) -> None:
    fake_port_probe(monkeypatch, in_use=True)
    calls = fake_http_server(monkeypatch)

    with pytest.raises(ValueError, match="Port 8765 is in use"):
        mcp_server.main(http="127.0.0.1:8765")

    assert calls == []


class FakeScreen:
    def capture(self, monitor: int | None = None) -> Shot:
        return Shot(Image.new("RGB", (4, 2), "white"), 1, (0, 0), 1.0)


class FakeGrounder:
    def locate(self, shot: Shot, target: str, window: Window | None = None) -> Point:
        return Point(25, 50)


class FakeActuator:
    def __init__(self) -> None:
        self.clicks: list[tuple[int, int]] = []

    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> None:
        self.clicks.append((x, y))


def letter_runtime(tmp_path: Path, **parts: Any) -> Desktop:
    """The API on a desktop in memory, with one window that has a Send button."""
    letter = Pane(1, "Letter", app="Editor")
    letter.button("Send", lambda: setattr(letter, "typed", letter.typed + "sent "))
    desk = Desktop(letter)
    config = {"action_log": str(tmp_path / "actions.jsonl")}
    runtime = api.Runtime(
        config, screen=desk, actuator=desk, grounder=desk, elements=desk, windows=desk, **parts
    )
    api.use_runtime(runtime)
    return desk


def structured(result: Any) -> dict[str, Any]:
    assert result.structured_content is not None
    return dict(result.structured_content)


def test_mcp_screenshot_schema_describes_and_validates_monitor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_capture(*args: Any) -> dict[str, Any]:
        pytest.fail("invalid monitor should be rejected before capture")

    monkeypatch.setattr(api, "screenshot", unexpected_capture)

    async def scenario() -> None:
        async with Client(create_server()) as session:
            tools = await session.list_tools()
            screenshot = next(tool for tool in tools.tools if tool.name == "screenshot")
            monitor = screenshot.input_schema["properties"]["monitor"]
            assert any(item.get("minimum") == 1 for item in monitor["anyOf"])
            assert "configured monitor" in monitor["description"]
            assert "pointer" in monitor["description"]
            for value in (0, -1):
                response = await session.call_tool("screenshot", {"monitor": value})
                assert response.is_error

    asyncio.run(scenario())


def test_mcp_point_explains_how_to_open_the_overlay(tmp_path: Path) -> None:
    letter_runtime(tmp_path)

    async def scenario() -> None:
        async with Client(create_server()) as session:
            payload = structured(await session.call_tool("point", {"target": "Send"}))
            assert not payload["ok"]
            assert 'localdive point "<target>"' in payload["fix"]

    asyncio.run(scenario())


def test_mcp_tools_screenshot_and_risk_refusal(tmp_path: Path) -> None:
    actuator = FakeActuator()
    api.use_runtime(
        api.Runtime(
            {"action_log": str(tmp_path / "actions.jsonl")},
            screen=FakeScreen(),
            actuator=actuator,
            grounder=FakeGrounder(),
            elements=FakeElements(),
            windows=NoWindows("no desktop in tests"),
        )
    )
    server = create_server()

    async def scenario() -> None:
        async with Client(server) as session:
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            assert {
                "screenshot",
                "controls",
                "locate",
                "click",
                "type_text",
                "press_keys",
                "scroll",
                "open",
                "point",
                "say",
                "listen",
                "run_task",
                "status",
            } <= names

            captured = await session.call_tool("screenshot", {"max_side": 1280})
            assert any(isinstance(item, ImageContent) for item in captured.content)
            text = next(item for item in captured.content if isinstance(item, TextContent))
            assert json.loads(text.text)["width"] == 4

            refused = await session.call_tool("click", {"target": "Send"})
            assert not structured(refused)["ok"]
            assert actuator.clicks == []

    asyncio.run(scenario())


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_mcp_elicitation_allow_and_decline(tmp_path: Path, mode: Literal["auto", "legacy"]) -> None:
    desk = letter_runtime(tmp_path)
    server = create_server()
    questions: list[str] = []

    responses = iter(
        [
            ElicitResult(action="accept", content={"approved": True}),
            ElicitResult(action="decline"),
        ]
    )

    async def respond(context: Any, params: Any) -> ElicitResult:
        questions.append(params.message)
        return next(responses)

    async def scenario() -> None:
        async with Client(server, mode=mode, elicitation_callback=respond) as session:
            approved = await session.call_tool("click", {"target": "Send"})
            declined = await session.call_tool("click", {"target": "Send"})
            assert structured(approved)["ok"], structured(approved)
            assert not structured(declined)["ok"]
            assert structured(declined)["code"] == "declined"

    asyncio.run(scenario())
    assert desk.presses("Send") == 1
    assert len(questions) == 2 and all('Click "Send"' in text for text in questions)


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_mcp_elicitation_title_bar_close_allow_and_decline(
    tmp_path: Path, mode: Literal["auto", "legacy"]
) -> None:
    window = Pane(1, "Notes", app="Editor")
    window.button(
        "Close",
        lambda: setattr(window, "typed", window.typed + "closed "),
        closes_window=True,
    )
    desk = Desktop(window)
    api.use_runtime(
        api.Runtime(
            {"action_log": str(tmp_path / "actions.jsonl")},
            screen=desk,
            actuator=desk,
            grounder=desk,
            elements=desk,
            windows=desk,
        )
    )
    server = create_server()
    questions: list[str] = []

    responses = iter(
        [
            ElicitResult(action="accept", content={"approved": True}),
            ElicitResult(action="decline"),
        ]
    )

    async def respond(context: Any, params: Any) -> ElicitResult:
        questions.append(params.message)
        return next(responses)

    async def scenario() -> None:
        async with Client(server, mode=mode, elicitation_callback=respond) as session:
            approved = await session.call_tool("click", {"target": "Close"})
            declined = await session.call_tool("click", {"target": "Close"})
            assert structured(approved)["ok"], structured(approved)
            assert not structured(declined)["ok"]
            assert structured(declined)["code"] == "declined"

    asyncio.run(scenario())
    assert desk.presses("Close") == 1
    assert len(questions) == 2 and all('Click "Close"' in text for text in questions)

    # An ordinary in-app "Close" button (not marked closes_window) proceeds without asking.
    dialog = Pane(2, "Dialog", app="Editor")
    dialog.button("Close", lambda: setattr(dialog, "typed", dialog.typed + "closed "))
    desk.add(dialog)

    async def harmless_scenario() -> None:
        async with Client(server, mode=mode, elicitation_callback=respond) as session:
            result = await session.call_tool("click", {"target": "Close"})
            assert structured(result)["ok"], structured(result)

    asyncio.run(harmless_scenario())
    assert desk.presses("Close") == 2
    assert len(questions) == 2


def test_mcp_run_task_accepts_auto(monkeypatch: Any) -> None:
    calls: list[tuple[str, str, int]] = []

    def fake_run_task(goal: str, mode: str, max_steps: int) -> dict[str, Any]:
        calls.append((goal, mode, max_steps))
        return {"ok": True, "summary": "Routed"}

    monkeypatch.setattr(api, "run_task", fake_run_task)
    server = create_server()
    prompts: list[str] = []

    async def respond(context: Any, params: Any) -> ElicitResult:
        prompts.append(params.message)
        return ElicitResult(action="accept", content={"approved": True})

    async def scenario() -> None:
        async with Client(server, elicitation_callback=respond) as session:
            tools = await session.list_tools()
            run_task = next(tool for tool in tools.tools if tool.name == "run_task")
            assert "auto" in run_task.input_schema["properties"]["mode"]["enum"]
            assert "confirmation" not in run_task.input_schema["properties"]
            result = await session.call_tool(
                "run_task",
                {"goal": "What is open?", "mode": "auto"},
            )
            assert structured(result)["ok"]

    asyncio.run(scenario())
    assert calls == [("What is open?", "auto", 25)]
    assert len(prompts) == 1 and "What is open?" in prompts[0]


def test_mcp_run_task_max_steps_defaults_to_config_and_explicit_value_wins(
    monkeypatch: Any, tmp_path: Path
) -> None:
    calls: list[int] = []

    def fake_run_task(goal: str, mode: str, max_steps: int) -> dict[str, Any]:
        calls.append(max_steps)
        return {"ok": True, "summary": "Routed"}

    monkeypatch.setattr(api, "run_task", fake_run_task)
    previous_runtime = api._runtime
    monkeypatch.setattr(api, "_runtime", previous_runtime)
    letter_runtime(tmp_path)
    api._get_runtime().config["max_steps"] = 7
    server = create_server()

    async def scenario() -> None:
        async with Client(server) as session:
            tools = await session.list_tools()
            run_task = next(tool for tool in tools.tools if tool.name == "run_task")
            schema = run_task.input_schema["properties"]["max_steps"]
            integer = next(
                option for option in schema.get("anyOf", [schema]) if option["type"] == "integer"
            )
            assert integer["minimum"] == 1 and integer["maximum"] == 200

            result = await session.call_tool("run_task", {"goal": "First"})
            assert structured(result)["ok"]
            result = await session.call_tool("run_task", {"goal": "Second", "max_steps": 3})
            assert structured(result)["ok"]

    asyncio.run(scenario())
    assert calls == [7, 3]


def test_mcp_run_task_passes_max_seconds_only_when_given(monkeypatch: Any, tmp_path: Path) -> None:
    budgets: list[dict[str, Any]] = []

    def fake_run_task(goal: str, mode: str, max_steps: int, **budget: Any) -> dict[str, Any]:
        budgets.append(budget)
        return {"ok": True, "summary": "Done"}

    monkeypatch.setattr(api, "run_task", fake_run_task)
    monkeypatch.setattr(api, "_runtime", api._runtime)
    letter_runtime(tmp_path)
    server = create_server()

    async def scenario() -> None:
        async with Client(server) as session:
            tools = await session.list_tools()
            run_task = next(tool for tool in tools.tools if tool.name == "run_task")
            schema = run_task.input_schema["properties"]["max_seconds"]
            number = next(
                option for option in schema.get("anyOf", [schema]) if option["type"] == "number"
            )
            assert number["minimum"] == 0
            assert "configured max_seconds" in schema["description"]

            for arguments in (
                {},
                {"max_seconds": 30},
                {"max_seconds": 0},
                {"max_seconds": 30, "app": "Notes"},
            ):
                result = await session.call_tool("run_task", {"goal": "Wait", **arguments})
                assert structured(result)["ok"]
            refused = await session.call_tool("run_task", {"goal": "Wait", "max_seconds": -1})
            assert refused.is_error

    asyncio.run(scenario())
    # Without the argument the configured max_seconds applies inside api.run_task.
    assert budgets == [
        {},
        {"max_seconds": 30},
        {"max_seconds": 0},
        {"app": "Notes", "max_seconds": 30},
    ]


def test_mcp_run_task_confirmation_accept_decline_and_unavailable_default_mode(
    monkeypatch: Any,
) -> None:
    outcomes: list[Any] = []

    def fake_run_task(goal: str, mode: str, max_steps: int) -> dict[str, Any]:
        confirmer = api._task_confirmer.get()
        assert confirmer is not None
        try:
            outcomes.append(confirmer("Allow click?"))
        except ConfirmationUnavailable:
            outcomes.append("unavailable")
        return {"ok": True, "summary": "Routed"}

    monkeypatch.setattr(api, "run_task", fake_run_task)
    server = create_server()
    responses = iter(
        [
            ElicitResult(action="accept", content={"approved": True}),
            ElicitResult(action="decline"),
        ]
    )

    async def respond(context: Any, params: Any) -> ElicitResult:
        return next(responses)

    async def scenario() -> None:
        async with Client(server, elicitation_callback=respond) as session:
            for _ in range(2):
                result = await session.call_tool("run_task", {"goal": "Send the form"})
                assert structured(result)["ok"]
        async with Client(server) as session:
            result = await session.call_tool("run_task", {"goal": "Send the form"})
            assert structured(result)["ok"]

    asyncio.run(scenario())
    assert outcomes == [True, False, "unavailable"]


class LowConfidenceDecider:
    def decide(
        self, state: dict[str, object], questions: dict[str, Any], **options: Any
    ) -> Decision:
        result = FieldResult("e0", {"e0": 0.48, "enter": 0.3, "done": 0.12}, 0.48)
        return Decision({"action": result}, "fake", 0.0, False)


class FakeElements:
    def snapshot(
        self, max_elements: int = 200, timeout_s: float = 1.5, window: Window | None = None
    ) -> Snapshot:
        button = Element(0, "button", "Save", None, (0, 0, 10, 10))
        return Snapshot("TestApp", "Editor", (button,), "fake")


def test_mcp_low_confidence_without_elicitation_lists_options(tmp_path: Path) -> None:
    actuator = FakeActuator()
    api.use_runtime(
        api.Runtime(
            {"action_log": str(tmp_path / "actions.jsonl")},
            screen=FakeScreen(),
            actuator=actuator,
            grounder=FakeGrounder(),
            decider=LowConfidenceDecider(),
            elements=FakeElements(),
            windows=NoWindows("no desktop in tests"),
        )
    )
    server = create_server()

    async def scenario() -> None:
        async with Client(server) as session:
            result = await session.call_tool("run_task", {"goal": "Get the document ready"})
            payload = structured(result)
            assert not payload["ok"]
            assert 'click button "Save" (48%)' in payload["error"]
            assert "press enter (30%)" in payload["error"]
            assert "the goal is complete" not in payload["error"]

    asyncio.run(scenario())
    assert actuator.clicks == []


def test_mcp_run_task_passes_the_app_scope(monkeypatch: Any) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run_task(goal: str, mode: str, max_steps: int, **scope: Any) -> dict[str, Any]:
        calls.append(scope)
        return {"ok": True, "summary": "Done"}

    monkeypatch.setattr(api, "run_task", fake_run_task)

    async def respond(context: Any, params: Any) -> ElicitResult:
        return ElicitResult(action="accept", content={"approved": True})

    async def scenario() -> None:
        async with Client(create_server(), elicitation_callback=respond) as session:
            tools = await session.list_tools()
            run_task = next(tool for tool in tools.tools if tool.name == "run_task")
            assert "TextEdit" in run_task.input_schema["properties"]["app"]["description"]
            task = {"goal": "Save the note", "max_steps": 5}
            await session.call_tool("run_task", {**task, "app": "TextEdit"})
            await session.call_tool("run_task", task)
            empty = await session.call_tool("run_task", {**task, "app": ""})
            assert empty.is_error

    asyncio.run(scenario())
    assert calls == [{"app": "TextEdit"}, {}]


class FormElements:
    def snapshot(
        self, max_elements: int = 200, timeout_s: float = 1.5, window: Window | None = None
    ) -> Snapshot:
        return Snapshot(
            "Mail",
            "New message",
            (
                Element(0, "textbox", "To", "secret@example.com", (10, 20, 300, 24), focused=True),
                Element(1, "checkbox", "Copy me", None, (10, 50, 80, 20), checked=True),
                Element(2, "button", "Send", None, (10, 80, 60, 24), enabled=False),
            ),
            "uia",
        )


class BrokenElements:
    def snapshot(
        self, max_elements: int = 200, timeout_s: float = 1.5, window: Window | None = None
    ) -> Snapshot:
        raise OSError("UI Automation timed out")


def call_controls(elements: Any) -> dict[str, Any]:
    api.use_runtime(
        api.Runtime(
            {}, screen=FakeScreen(), elements=elements, windows=NoWindows("no desktop in tests")
        )
    )

    async def scenario() -> dict[str, Any]:
        async with Client(create_server()) as session:
            return structured(await session.call_tool("controls", {}))

    return asyncio.run(scenario())


def test_mcp_controls_lists_the_front_window_without_values() -> None:
    result = call_controls(FormElements())

    assert result["ok"]
    assert (result["app"], result["window"], result["source"], result["note"]) == (
        "Mail",
        "New message",
        "uia",
        "",
    )
    assert result["controls"] == [
        {
            "id": 0,
            "role": "textbox",
            "name": "To",
            "state": {"enabled": True, "focused": True, "visible": True},
            "box": [10, 20, 300, 24],
        },
        {
            "id": 1,
            "role": "checkbox",
            "name": "Copy me",
            "state": {"enabled": True, "focused": False, "visible": True, "checked": True},
            "box": [10, 50, 80, 20],
        },
        {
            "id": 2,
            "role": "button",
            "name": "Send",
            "state": {"enabled": False, "focused": False, "visible": True},
            "box": [10, 80, 60, 24],
        },
    ]
    assert "secret@example.com" not in json.dumps(result)


@pytest.mark.parametrize(
    "elements,note",
    [
        (NullSource("Accessibility backend is unavailable"), "backend is unavailable"),
        (BrokenElements(), "UI Automation timed out"),
    ],
)
def test_mcp_controls_without_a_tree_returns_an_empty_list_and_the_reason(
    elements: Any, note: str
) -> None:
    result = call_controls(elements)

    assert result["ok"]
    assert result["controls"] == []
    assert note in result["note"]


def test_mcp_controls_is_read_only() -> None:
    tools = {tool.name: tool for tool in asyncio.run(create_server().list_tools())}
    annotations = tools["controls"].annotations
    assert annotations is not None
    assert annotations.read_only_hint
    assert annotations == tools["screenshot"].annotations


def test_every_tool_and_argument_is_described() -> None:
    for tool in asyncio.run(create_server().list_tools()):
        assert tool.description, tool.name
        for name, schema in tool.input_schema["properties"].items():
            assert schema.get("description"), f"{tool.name}.{name}"


def waiting_runtime(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[api.Runtime, Any]:
    """A run_task that reports one step and then works until it is stopped."""
    runtime = api.Runtime(
        {"action_log": str(tmp_path / "actions.jsonl")},
        screen=FakeScreen(),
        windows=NoWindows("no desktop in tests"),
    )
    api.use_runtime(runtime)
    started = threading.Event()

    def run_task(goal: str, mode: str, max_steps: int) -> dict[str, Any]:
        runtime.bus.emit("step", step=1, max_steps=max_steps)
        started.set()
        while goal == "wait" and not runtime.stop.stopped:
            threading.Event().wait(0.01)
        return {"ok": not runtime.stop.stopped, "error": "", "code": "not_found"}

    monkeypatch.setattr(api, "run_task", run_task)
    return runtime, started


def test_a_running_task_reports_progress_and_can_be_cancelled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    runtime, started = waiting_runtime(monkeypatch, tmp_path)
    progress: list[str | None] = []

    async def on_progress(value: float, total: float | None, message: str | None) -> None:
        progress.append(message)

    async def scenario() -> None:
        async with Client(create_server()) as session:
            call = asyncio.create_task(
                session.call_tool("run_task", {"goal": "wait"}, progress_callback=on_progress)
            )
            assert await asyncio.to_thread(started.wait, 5)
            # The server answers while the task is running.
            assert structured(await session.call_tool("status", {}))["ok"]
            call.cancel()
            with pytest.raises(asyncio.CancelledError):
                await call
            # The stop belongs to the cancelled call only.
            assert structured(await session.call_tool("run_task", {"goal": "short"}))["ok"]
            assert runtime.stop.stopped is False

    asyncio.run(scenario())
    assert progress == ["Step 1/25"]


def test_a_failure_always_has_a_reason_and_a_fix(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    api.use_runtime(api.Runtime({}, screen=FakeScreen(), windows=NoWindows("no desktop in tests")))
    failed = {"ok": False, "error": "", "code": "not_found"}
    monkeypatch.setattr(api, "run_task", lambda goal, mode, max_steps: dict(failed))

    async def scenario() -> None:
        async with Client(create_server()) as session:
            payload = structured(await session.call_tool("run_task", {"goal": "Click Save"}))
            assert "gave no reason" in payload["error"]
            assert "Bring the window" in payload["fix"]

    asyncio.run(scenario())


def test_a_client_that_cannot_ask_gets_the_option(tmp_path: Path) -> None:
    desk = letter_runtime(tmp_path)

    async def scenario(allow_risky: bool) -> dict[str, Any]:
        server = create_server(allow_risky=allow_risky)
        async with Client(server) as session:
            return structured(await session.call_tool("click", {"target": "Send"}))

    refused = asyncio.run(scenario(False))
    assert refused["code"] == "needs_user"
    assert "cannot ask questions" in refused["reason"]
    assert "--allow-risky" in refused["fix"]
    assert desk.input() == []
    assert asyncio.run(scenario(True))["ok"]
    assert desk.input() == [("left", "Send")]


def test_stdout_carries_only_the_protocol() -> None:
    noisy = """
import os
from localdive import api, mcp_server
def status():
    print("noise from a library")
    os.write(1, b"noise from a child process\\n")
    return {"ok": True, "version": "test"}
api.status = status
mcp_server.main()
"""

    async def scenario() -> None:
        server = StdioServerParameters(command=sys.executable, args=["-c", noisy])
        async with Client(server) as session:
            assert structured(await session.call_tool("status", {}))["version"] == "test"

    asyncio.run(asyncio.wait_for(scenario(), 60))


def test_http_address_is_loopback_only() -> None:
    assert parse_address("127.0.0.1:8765") == ("127.0.0.1", 8765)
    assert parse_address("8765") == ("127.0.0.1", 8765)
    assert parse_address("[::1]:8765") == ("::1", 8765)
    assert parse_address("localhost:8765") == ("localhost", 8765)
    refused = ("0.0.0.0:8765", "192.168.1.5:8765", "example.com:8765", ":8765", "127.0.0.2:8765")
    for address in refused:
        with pytest.raises(ValueError, match="only accepts connections from it"):
            parse_address(address)
    for address in ("127.0.0.1", "127.0.0.1:0", "127.0.0.1:99999"):
        with pytest.raises(ValueError, match="no valid port"):
            parse_address(address)


def test_mcp_elicitation_uses_active_window_app_and_skips_forbidden(
    tmp_path: Path, monkeypatch: Any
) -> None:
    slack_pane = Pane(1, "General", app="Slack")
    slack_pane.button("Message", role="textbox")
    slack_pane.on_key = lambda keys: setattr(slack_pane, "typed", slack_pane.typed + " sent")
    desk = Desktop(slack_pane)
    api.use_runtime(
        api.Runtime(
            {"action_log": str(tmp_path / "actions.jsonl")},
            screen=desk,
            actuator=desk,
            grounder=desk,
            elements=desk,
            windows=desk,
        )
    )
    monkeypatch.setattr(
        mcp_server,
        "active_window",
        lambda: SimpleNamespace(title="General", app="Slack"),
    )
    server = create_server()
    questions: list[str] = []
    responses = iter(
        [
            ElicitResult(action="decline"),
            ElicitResult(action="accept", content={"approved": True}),
            ElicitResult(action="accept", content={"approved": True}),
        ]
    )

    async def respond(context: Any, params: Any) -> ElicitResult:
        questions.append(params.message)
        return next(responses)

    async def slack_scenario() -> tuple[dict[str, Any], list[tuple[Any, ...]], dict[str, Any]]:
        async with Client(server, elicitation_callback=respond) as session:
            declined = structured(
                await session.call_tool("type_text", {"text": "Approved", "enter": True})
            )
            after_decline = desk.input()
            accepted = structured(
                await session.call_tool("type_text", {"text": "Approved", "enter": True})
            )
            return declined, after_decline, accepted

    declined, after_decline, accepted = asyncio.run(slack_scenario())
    assert not declined["ok"]
    assert declined["code"] == "declined"
    assert after_decline == []
    assert accepted["ok"], accepted
    assert ("type", "Approved") in desk.input()
    assert ("keys", "enter") in desk.input()
    assert len(questions) == 2
    assert all("Type text" in q for q in questions)

    # Accepting a risky password type_text must succeed (RiskConfirmation is unhashable).
    login_pane = Pane(2, "Login", app="Browser")
    password_field = login_pane.button("Password", role="textbox")
    login_desk = Desktop(login_pane)
    api.use_runtime(
        api.Runtime(
            {"action_log": str(tmp_path / "actions_login.jsonl")},
            screen=login_desk,
            actuator=login_desk,
            grounder=login_desk,
            elements=login_desk,
            windows=login_desk,
        )
    )
    monkeypatch.setattr(
        mcp_server,
        "active_window",
        lambda: SimpleNamespace(title="Login", app="Browser"),
    )

    async def password_scenario() -> dict[str, Any]:
        async with Client(server, elicitation_callback=respond) as session:
            return structured(
                await session.call_tool("type_text", {"text": "hunter2", "target": "Password"})
            )

    typed_secret = asyncio.run(password_scenario())
    assert typed_secret["ok"], typed_secret
    assert password_field.value == "hunter2"
    assert len(questions) == 3

    # A forbidden system dialog must not elicit an Allow/Deny form; executor refuses it.
    uac_pane = Pane(3, "", app="SecurityAgent")
    uac_pane.button("Allow", lambda: None)
    uac_desk = Desktop(uac_pane)
    api.use_runtime(
        api.Runtime(
            {"action_log": str(tmp_path / "actions2.jsonl")},
            screen=uac_desk,
            actuator=uac_desk,
            grounder=uac_desk,
            elements=uac_desk,
            windows=uac_desk,
        )
    )
    monkeypatch.setattr(
        mcp_server,
        "active_window",
        lambda: SimpleNamespace(title="", app="SecurityAgent"),
    )

    async def uac_scenario() -> dict[str, Any]:
        async with Client(server, elicitation_callback=respond) as session:
            return structured(await session.call_tool("click", {"target": "Allow"}))

    blocked = asyncio.run(uac_scenario())
    assert not blocked["ok"]
    assert blocked["code"] == "needs_user"
    assert len(questions) == 3
    assert uac_desk.input() == []

