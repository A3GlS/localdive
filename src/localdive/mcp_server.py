import asyncio
import json
import socket
import sys
from collections.abc import Callable
from typing import Annotated, Any, Literal

import anyio
from mcp.server.mcpserver import Context, Elicit, ElicitationResult, MCPServer, Resolve
from mcp.types import ImageContent, TextContent, ToolAnnotations
from pydantic import BaseModel, Field

from localdive import api
from localdive.agent.result import ConfirmationUnavailable
from localdive.agent.targets import CONTROLS, exact, readings
from localdive.linux_session import NO_DESKTOP, adopt_desktop
from localdive.perception.screen import active_window
from localdive.report import NO_REASON, fix_for, print_events
from localdive.safety.policy import SafetyPolicy

INSTRUCTIONS = (
    "localdive sees and controls the desktop of the person who runs it, with local models only. "
    "For anything with more than one step, give run_task the whole goal in the person's words. "
    "Use the single tools for one exact action, and screenshot to check what happened. "
    "Every result has ok. When ok is false, error says why and fix says what to do: tell the "
    "person, and do not repeat the same call unchanged."
)
_ASK_FIX = (
    "Use an MCP client with elicitation, or start the server with 'localdive mcp --allow-risky' "
    "to allow risky actions without a question."
)
_LOOK = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
_SHOW = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
_ACT = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True)

Target = Annotated[
    str,
    Field(
        description='What to look for, in the words on the screen: "Save button", "Search field".'
    ),
]
OptionalTarget = Annotated[
    str | None,
    Field(description="Click this control first. Leave it out to use what has the focus."),
]


class RiskConfirmation(BaseModel):
    # Without a default, so a client never offers yes as the answer of an empty form.
    approved: bool = Field(title="Allow", description="Allow this action once.")


# Plain resolver outcomes, neither of them schema-validated like an elicited
# RiskConfirmation: the client cannot be asked (no form elicitation), or no
# question was needed before the call started (the action looked safe, the
# overlay will ask, or risky actions are allowed). Keeping them apart lets a
# mid-call question say which happened instead of reading as a decline.
_UNAVAILABLE = "confirmation-unavailable"
_NOT_REQUIRED = "confirmation-not-required"

Confirmation = ElicitationResult[RiskConfirmation]
ConfirmationOutcome = RiskConfirmation | Elicit[RiskConfirmation] | str


def _can_elicit(ctx: Context) -> bool:
    try:
        capabilities = ctx.client_capabilities
    except Exception:
        return False
    elicitation = capabilities.elicitation if capabilities is not None else None
    # A bare elicitation capability counts as form support; url-only does not.
    return elicitation is not None and (elicitation.form is not None or elicitation.url is None)


def _approved(confirmation: Confirmation) -> bool:
    data = getattr(confirmation, "data", None)
    return confirmation.action == "accept" and isinstance(data, RiskConfirmation) and data.approved


def _policy(allow_risky: bool) -> SafetyPolicy:
    base = api._policy(api._get_runtime())
    return SafetyPolicy(yolo=allow_risky or base.yolo, dry_run=base.dry_run)


def _target_closes_window(runtime: Any, action: str, arguments: dict[str, Any]) -> bool:
    if action != "click":
        return False
    target = arguments.get("target")
    if not isinstance(target, str) or not target.strip():
        return False
    try:
        windows = getattr(runtime, "windows", None)
        window = windows.target() if windows is not None else None
        snapshot = runtime.get_elements().snapshot(window=window)
    except Exception:
        return False
    for reading in readings(target):
        if not reading.name:
            continue
        found = [
            element for element in exact(reading, snapshot.elements) if element.role in CONTROLS
        ]
        if found:
            return any(element.closes_window for element in found)
    return False


def _checked(result: dict[str, Any]) -> dict[str, Any]:
    """Every failure says why and, when it is known, what to do."""
    if result.get("ok"):
        return result
    fix = _ASK_FIX if result.get("code") == "needs_user" else fix_for(result)
    return {
        **result,
        "error": result.get("error") or result.get("reason") or NO_REASON,
        **({"fix": fix} if fix else {}),
    }


def create_server(
    *,
    allow_risky: bool = False,
    config: dict[str, Any] | None = None,
) -> MCPServer:
    if config is not None:
        api.configure(config)
    server = MCPServer("localdive", instructions=INSTRUCTIONS, log_level="WARNING")
    # There is one mouse and one keyboard, so calls that use them wait for each other.
    desktop = anyio.Lock()

    # Confirmation goes through Resolve so it works on the 2026-07-28
    # protocol, where elicitation rides InputRequiredResult instead of a
    # server-to-client back-channel. The resolver judges the call the way
    # the executor will and asks before the tool body runs; the answer is
    # then handed to use_desktop, whose confirm callback replays it when
    # the executor asks mid-call. A question the resolver did not foresee
    # (it judges the named target, the executor the control it finds)
    # cannot be asked mid-call on the new protocol, so it is refused as
    # needs_user rather than guessed.
    def _action_confirmation(
        ctx: Context, action: str, what: str, arguments: dict[str, Any]
    ) -> ConfirmationOutcome:
        runtime = api._get_runtime()
        window = active_window()
        window_app = getattr(window, "app", "")
        policy = _policy(allow_risky)
        decision = policy.evaluate(action, arguments, window.title, window_app=window_app)
        if (
            not decision.confirmation_required
            and not policy.yolo
            and runtime.overlay is None
            and _target_closes_window(runtime, action, arguments)
        ):
            decision = policy.evaluate(
                action, arguments, window.title, window_app=window_app, closes_window=True
            )
        if decision.forbidden or not decision.confirmation_required or runtime.overlay is not None:
            return _NOT_REQUIRED
        if not _can_elicit(ctx):
            return _UNAVAILABLE
        where = f" in {window.title}" if window.title else ""
        return Elicit(f"{what}{where}? {decision.reason}", RiskConfirmation)

    def _click_confirmation(
        ctx: Context,
        target: str | None = None,
        x: int | None = None,
        y: int | None = None,
        button: str = "left",
        double: bool = False,
    ) -> ConfirmationOutcome:
        arguments = {"target": target, "x": x, "y": y, "button": button, "double": double}
        what = f'Click "{target}"' if target else f"Click at ({x}, {y})"
        return _action_confirmation(ctx, "click", what, arguments)

    def _type_text_confirmation(
        ctx: Context, text: str, target: str | None = None, enter: bool = False
    ) -> ConfirmationOutcome:
        arguments = {"text": text, "target": target, "enter": enter}
        what = f'Type into "{target}"' if target else "Type text"
        return _action_confirmation(ctx, "type_text", what, arguments)

    def _press_keys_confirmation(ctx: Context, keys: list[str]) -> ConfirmationOutcome:
        what = f"Press {'+'.join(keys)}"
        return _action_confirmation(ctx, "press_keys", what, {"keys": keys})

    def _open_confirmation(ctx: Context, what: str) -> ConfirmationOutcome:
        return _action_confirmation(ctx, "open", f"Open {what}", {"what": what})

    def _run_task_confirmation(
        ctx: Context,
        goal: str,
        mode: Literal["do", "show", "auto"] = "do",
        max_steps: int | None = None,
        max_seconds: float | None = None,
    ) -> ConfirmationOutcome:
        # Confirmations arise mid-task, after Resolve has run, so run_task
        # asks once up front: approving covers the risky and low-confidence
        # confirmations for this goal, declining runs the task with those
        # confirmations refused.
        runtime = api._get_runtime()
        if allow_risky or runtime.overlay is not None:
            return _NOT_REQUIRED
        if not _can_elicit(ctx):
            return _UNAVAILABLE
        return Elicit(
            "Approve the confirmations that arise during this run_task goal "
            f"(risky or low-confidence actions) without being asked again? Goal: {goal}",
            RiskConfirmation,
        )

    async def use_desktop(
        ctx: Context,
        call: Callable[[], dict[str, Any]],
        confirmation: Confirmation | None = None,
        *,
        short_circuit_declined: bool = False,
    ) -> dict[str, Any]:
        """Run blocking work in a thread, with progress, questions and cancellation."""
        data = getattr(confirmation, "data", None)
        if (
            short_circuit_declined
            and confirmation is not None
            and data != _NOT_REQUIRED
            and data != _UNAVAILABLE
            and not _approved(confirmation)
        ):
            return _checked(
                {
                    "ok": False,
                    "summary": "You said no, so nothing was done.",
                    "error": "You said no, so nothing was done.",
                    "code": "declined",
                    "reason": "The action was declined.",
                }
            )
        runtime = api._get_runtime()
        loop = asyncio.get_running_loop()
        reported = 0

        def report(line: str) -> None:
            nonlocal reported
            reported += 1
            message = ctx.report_progress(reported, message=line.strip())
            asyncio.run_coroutine_threadsafe(message, loop)

        def confirm(prompt: str) -> bool:
            if runtime.overlay is not None:
                return runtime.overlay.ask_confirm(prompt)
            if confirmation is None or getattr(confirmation, "data", None) == _UNAVAILABLE:
                raise ConfirmationUnavailable(
                    f"{prompt} The person has to decide, and this MCP client cannot ask questions."
                )
            if getattr(confirmation, "data", None) == _NOT_REQUIRED:
                raise ConfirmationUnavailable(
                    f"{prompt} The person has to decide, and this question only came "
                    "up while the call was already running, so it could not be asked "
                    "beforehand."
                )
            return _approved(confirmation)

        def work() -> dict[str, Any]:
            with api._with_task_confirmer(confirm):
                if not allow_risky:
                    return call()
                with api._approved_risk():
                    return call()

        async with desktop:
            runtime.stop.reset()
            end_report = print_events(runtime.bus, report)
            task = asyncio.ensure_future(asyncio.to_thread(work))
            try:
                return _checked(await asyncio.shield(task))
            except asyncio.CancelledError:
                # The thread cannot be killed. It stops at its next check, and only then may
                # another call use the mouse.
                runtime.stop.stop()
                with anyio.CancelScope(shield=True):
                    await asyncio.wait({task})
                raise
            finally:
                end_report()

    @server.tool(annotations=_LOOK, structured_output=False)
    async def screenshot(
        monitor: Annotated[
            int | None,
            Field(
                description=(
                    "Monitor number, starting at 1. Omit to use the configured monitor "
                    "or, if none is configured, the monitor under the pointer."
                ),
                ge=1,
            ),
        ] = None,
        max_side: Annotated[
            int, Field(description="Longest side of the returned image in pixels.", ge=64, le=4096)
        ] = 1280,
    ) -> list[TextContent | ImageContent]:
        """Take a picture of the screen. Use it to see the current state or to check a result."""
        result = _checked(await asyncio.to_thread(api.screenshot, monitor, max_side))
        image = result.pop("png_base64", None)
        content: list[TextContent | ImageContent] = [
            TextContent(type="text", text=json.dumps(result))
        ]
        if image is not None:
            content.append(ImageContent(type="image", data=image, mimeType="image/png"))
        return content

    @server.tool(annotations=_LOOK)
    async def controls() -> dict[str, Any]:
        """List the controls of the front window: id, role, name, state and box. Field values
        are left out. An empty list means the window shows no controls, so use screenshot.
        """
        return _checked(await asyncio.to_thread(api.controls))

    @server.tool(annotations=_LOOK)
    async def locate(ctx: Context, target: Target) -> dict[str, Any]:
        """Find one control on the screen and return its position. Does not click."""
        return await use_desktop(ctx, lambda: api.locate(target))

    @server.tool(annotations=_ACT)
    async def click(
        ctx: Context,
        confirmation: Annotated[Confirmation, Resolve(_click_confirmation)],
        target: Annotated[
            str | None,
            Field(description='What to click, in the words on the screen: "Save button".'),
        ] = None,
        x: Annotated[
            int | None, Field(description="Horizontal position, when there is no target.")
        ] = None,
        y: Annotated[
            int | None, Field(description="Vertical position, when there is no target.")
        ] = None,
        button: Annotated[
            Literal["left", "right", "middle"], Field(description="Mouse button.")
        ] = "left",
        double: Annotated[bool, Field(description="Double click.")] = False,
    ) -> dict[str, Any]:
        """Click one control. Give a target, or x and y from locate."""
        return await use_desktop(ctx, lambda: api.click(target, x, y, button, double), confirmation)

    @server.tool(annotations=_ACT)
    async def type_text(
        ctx: Context,
        confirmation: Annotated[Confirmation, Resolve(_type_text_confirmation)],
        text: Annotated[str, Field(description="The exact text to type.")],
        target: OptionalTarget = None,
        enter: Annotated[bool, Field(description="Press Enter after the text.")] = False,
    ) -> dict[str, Any]:
        """Type text into a field. For shortcuts use press_keys."""
        return await use_desktop(
            ctx,
            lambda: api.type_text(text, target, enter),
            confirmation,
            short_circuit_declined=True,
        )

    @server.tool(annotations=_ACT)
    async def press_keys(
        ctx: Context,
        confirmation: Annotated[Confirmation, Resolve(_press_keys_confirmation)],
        keys: Annotated[
            list[str],
            Field(
                description='Keys to hold together, in order: ["ctrl", "s"], ["cmd", "c"], '
                '["enter"].',
                min_length=1,
            ),
        ],
    ) -> dict[str, Any]:
        """Press one key or one shortcut in the window that has the focus."""
        return await use_desktop(ctx, lambda: api.press_keys(keys), confirmation)

    @server.tool(annotations=_SHOW)
    async def scroll(
        ctx: Context,
        direction: Annotated[
            Literal["up", "down", "left", "right"], Field(description="Where to scroll.")
        ],
        amount: Annotated[int, Field(description="Wheel steps.", ge=1, le=100)] = 5,
        target: Annotated[
            str | None, Field(description="Scroll over this. Leave out for the mouse position.")
        ] = None,
    ) -> dict[str, Any]:
        """Scroll at the mouse position or over a target."""
        return await use_desktop(ctx, lambda: api.scroll(direction, amount, target))

    @server.tool(annotations=_ACT)
    async def open(
        ctx: Context,
        confirmation: Annotated[Confirmation, Resolve(_open_confirmation)],
        what: Annotated[
            str, Field(description='App name, web address or file path: "Safari", "report.pdf".')
        ],
    ) -> dict[str, Any]:
        """Open an app, a web address or a file."""
        return await use_desktop(ctx, lambda: api.open(what), confirmation)

    @server.tool(annotations=_SHOW)
    async def point(
        ctx: Context,
        target: Target,
        note: Annotated[str, Field(description="Short text to show beside the ring.")] = "",
    ) -> dict[str, Any]:
        """Draw a ring around a control without clicking it.

        The standalone localdive mcp server has no overlay. Run localdive point
        "<target>" in a terminal to draw the ring.
        """
        return await use_desktop(ctx, lambda: api.point(target, note))

    @server.tool(annotations=_SHOW)
    async def say(
        ctx: Context, text: Annotated[str, Field(description="What to say.")]
    ) -> dict[str, Any]:
        """Speak a text aloud with the local voice."""
        return await use_desktop(ctx, lambda: api.say(text))

    @server.tool(annotations=_LOOK)
    async def listen(
        ctx: Context,
        seconds: Annotated[float, Field(description="How long to record.", ge=0.5, le=120)] = 8.0,
    ) -> dict[str, Any]:
        """Record the microphone and return what was said."""
        return await use_desktop(ctx, lambda: api.listen(seconds))

    @server.tool(annotations=_ACT)
    async def run_task(
        ctx: Context,
        confirmation: Annotated[Confirmation, Resolve(_run_task_confirmation)],
        goal: Annotated[str, Field(description="The whole task in the person's words.")],
        mode: Annotated[
            Literal["do", "show", "auto"],
            Field(
                description="do clicks and types, show points without clicking, auto also answers "
                "questions about the screen."
            ),
        ] = "do",
        max_steps: Annotated[
            int | None,
            Field(
                description="Stop after this many steps. Defaults to the configured max_steps.",
                ge=1,
                le=200,
            ),
        ] = None,
        app: Annotated[
            str | None,
            Field(
                description="Keep every step in the windows of this app, as localdive names it "
                "(the window owner on macOS, the file description on Windows, the window class "
                'on Linux): "TextEdit". Leave out to work in whichever window is in front.',
                min_length=1,
            ),
        ] = None,
        max_seconds: Annotated[
            float | None,
            Field(
                description="Start no step after this many seconds. 0 sets no time limit. "
                "Defaults to the configured max_seconds.",
                ge=0,
            ),
        ] = None,
    ) -> dict[str, Any]:
        """Carry out a whole task on the desktop and check each result.

        Reports progress for every step. Cancel the request to stop it.
        """
        if max_steps is None:
            max_steps = int(api._get_runtime().config.get("max_steps", 25))
        scope = {"app": app} if app else {}
        # Left out when not given, so the configured max_seconds applies.
        budget = {} if max_seconds is None else {"max_seconds": max_seconds}
        return await use_desktop(
            ctx, lambda: api.run_task(goal, mode, max_steps, **scope, **budget), confirmation
        )

    @server.tool(annotations=_LOOK)
    async def status() -> dict[str, Any]:
        """Return the version, the model profile, and whether the overlay and voice are on."""
        return _checked(api.status())

    return server


def parse_address(http: str) -> tuple[str, int]:
    """Read HOST:PORT or PORT. Only this computer may connect, so the host must be loopback."""
    host, separator, port_text = http.strip().rpartition(":")
    host = host.strip("[]") if separator else "127.0.0.1"
    if not port_text.isdigit() or not 1 <= int(port_text) <= 65535:
        raise ValueError(f"{http!r} has no valid port. Use 127.0.0.1:8765.")
    # Only for these three does the SDK check the Host header, which keeps web pages out.
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError(
            f"localdive controls this computer, so it only accepts connections from it, and "
            f"{host or 'an empty host'!r} may be open to others. Use 127.0.0.1:{port_text}."
        )
    return host, int(port_text)


def main(http: str | None = None, allow_risky: bool = False) -> None:
    if sys.platform == "linux" and not adopt_desktop():
        print(NO_DESKTOP, file=sys.stderr)
    if http is None:
        create_server(allow_risky=allow_risky).run()
        return
    host, port = parse_address(http)
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family) as probe:
        if probe.connect_ex((host, port)) == 0:
            raise ValueError(f"Port {port} is in use by another program. Choose another port.")
    shown = f"[{host}]" if ":" in host else host
    print(f"localdive MCP server: http://{shown}:{port}/mcp", file=sys.stderr)
    create_server(allow_risky=allow_risky).run("streamable-http", host=host, port=port)


if __name__ == "__main__":
    main()
