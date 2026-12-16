import asyncio
import json
import os
import socket
import sys
from collections.abc import Callable
from io import TextIOWrapper
from typing import Annotated, Any, Literal

import anyio
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.stdio import stdio_server
from mcp.types import (
    ClientCapabilities,
    ElicitationCapability,
    ImageContent,
    TextContent,
    ToolAnnotations,
)
from pydantic import BaseModel, Field

from localdive import api
from localdive.agent.result import ConfirmationUnavailable
from localdive.linux_session import NO_DESKTOP, adopt_desktop
from localdive.report import NO_REASON, describe_error, fix_for, missing_voice, print_events
from localdive.safety.killswitch import StoppedError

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


async def _ask(ctx: Context, prompt: str) -> bool:
    asks = ClientCapabilities(elicitation=ElicitationCapability())
    if not ctx.session.check_client_capability(asks):
        raise ConfirmationUnavailable(
            f"{prompt} The person has to decide, and this MCP client cannot ask questions."
        )
    try:
        result = await ctx.elicit(prompt, RiskConfirmation)
    except Exception as error:
        raise ConfirmationUnavailable(
            f"{prompt} The MCP client did not deliver an answer: {describe_error(error)}"
        ) from error
    return result.action == "accept" and result.data.approved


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
    host: str = "127.0.0.1",
    port: int = 8000,
) -> FastMCP:
    if config is not None:
        api.configure(config)
    server = FastMCP(
        "localdive", instructions=INSTRUCTIONS, host=host, port=port, log_level="WARNING"
    )
    # There is one mouse and one keyboard, so calls that use them wait for each other.
    desktop = anyio.Lock()

    async def use_desktop(ctx: Context, call: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        """Run blocking work in a thread, with progress, questions and cancellation."""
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
            answer = asyncio.run_coroutine_threadsafe(_ask(ctx, prompt), loop)
            while True:
                try:
                    return answer.result(timeout=0.2)
                except TimeoutError:
                    if runtime.stop.stopped:
                        answer.cancel()
                        raise StoppedError("Task stopped") from None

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
            int | None, Field(description="Monitor number, 1 is the first. Leave out for all.")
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
    async def locate(ctx: Context, target: Target) -> dict[str, Any]:
        """Find one control on the screen and return its position. Does not click."""
        return await use_desktop(ctx, lambda: api.locate(target))

    @server.tool(annotations=_ACT)
    async def click(
        ctx: Context,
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
        return await use_desktop(ctx, lambda: api.click(target, x, y, button, double))

    @server.tool(annotations=_ACT)
    async def type_text(
        ctx: Context,
        text: Annotated[str, Field(description="The exact text to type.")],
        target: OptionalTarget = None,
        enter: Annotated[bool, Field(description="Press Enter after the text.")] = False,
    ) -> dict[str, Any]:
        """Type text into a field. For shortcuts use press_keys."""
        return await use_desktop(ctx, lambda: api.type_text(text, target, enter))

    @server.tool(annotations=_ACT)
    async def press_keys(
        ctx: Context,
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
        return await use_desktop(ctx, lambda: api.press_keys(keys))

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
        what: Annotated[
            str, Field(description='App name, web address or file path: "Safari", "report.pdf".')
        ],
    ) -> dict[str, Any]:
        """Open an app, a web address or a file."""
        return await use_desktop(ctx, lambda: api.open(what))

    @server.tool(annotations=_SHOW)
    async def point(
        ctx: Context,
        target: Target,
        note: Annotated[str, Field(description="Short text to show beside the ring.")] = "",
    ) -> dict[str, Any]:
        """Draw a ring around a control without clicking it. Needs the localdive overlay."""
        return await use_desktop(ctx, lambda: api.point(target, note))

    @server.tool(annotations=_SHOW)
    async def say(
        ctx: Context, text: Annotated[str, Field(description="What to say.")]
    ) -> dict[str, Any]:
        """Speak a text aloud with the local voice."""
        runtime = api._get_runtime()
        if runtime.tts is None and runtime.overlay is None:
            return {"ok": False, "error": missing_voice("reply", runtime.config)}
        return await use_desktop(ctx, lambda: api.say(text))

    @server.tool(annotations=_LOOK)
    async def listen(
        ctx: Context,
        seconds: Annotated[float, Field(description="How long to record.", ge=0.5, le=120)] = 8.0,
    ) -> dict[str, Any]:
        """Record the microphone and return what was said."""
        runtime = api._get_runtime()
        if runtime.stt is None or runtime.listener is None:
            return {"ok": False, "error": missing_voice("listen", runtime.config)}
        return await use_desktop(ctx, lambda: api.listen(seconds))

    @server.tool(annotations=_ACT)
    async def run_task(
        ctx: Context,
        goal: Annotated[str, Field(description="The whole task in the person's words.")],
        mode: Annotated[
            Literal["do", "show", "auto"],
            Field(
                description="do clicks and types, show points without clicking, auto also answers "
                "questions about the screen."
            ),
        ] = "do",
        max_steps: Annotated[
            int, Field(description="Stop after this many steps.", ge=1, le=200)
        ] = 25,
    ) -> dict[str, Any]:
        """Carry out a whole task on the desktop and check each result.

        Reports progress for every step. Cancel the request to stop it.
        """
        return await use_desktop(ctx, lambda: api.run_task(goal, mode, max_steps))

    @server.tool(annotations=_LOOK)
    async def status() -> dict[str, Any]:
        """Return the version, the model profile, and whether the overlay and voice are on."""
        return _checked(api.status())

    return server


async def _run_stdio(server: FastMCP) -> None:
    """Keep stdout for the protocol: anything else that prints, libraries included, uses stderr."""
    protocol = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    sys.stdout = sys.stderr
    output = anyio.wrap_file(TextIOWrapper(protocol, encoding="utf-8", newline="\n"))
    async with stdio_server(stdout=output) as (incoming, outgoing):
        core = server._mcp_server
        await core.run(incoming, outgoing, core.create_initialization_options())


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
        anyio.run(_run_stdio, create_server(allow_risky=allow_risky))
        return
    host, port = parse_address(http)
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family) as probe:
        if probe.connect_ex((host, port)) == 0:
            raise ValueError(f"Port {port} is in use by another program. Choose another port.")
    shown = f"[{host}]" if ":" in host else host
    print(f"localdive MCP server: http://{shown}:{port}/mcp", file=sys.stderr)
    create_server(allow_risky=allow_risky, host=host, port=port).run("streamable-http")


if __name__ == "__main__":
    main()
