"""Keep a task inside the windows of one app."""

from __future__ import annotations

from localdive.agent.result import CommandFailed
from localdive.perception.windows import Window, WindowSource


class ScopedWindows:
    """A window source whose target is always a window of one app.

    The app is matched by the name the window source reports, ignoring case: the file description
    on Windows, the owner name on macOS and the window class on Linux. Every other call goes to the
    source unchanged, so the executor and the finder aim at the app without knowing about the scope.
    """

    def __init__(self, source: WindowSource, app: str) -> None:
        if not app.strip():
            raise ValueError("An app name is required")
        self.source = source
        self.app = app.strip()

    def matches(self, window: Window) -> bool:
        return (
            not window.own
            and not window.launcher
            and window.app.strip().casefold() == self.app.casefold()
        )

    def windows(self) -> list[Window]:
        return self.source.windows()

    def target(self) -> Window | None:
        found = [window for window in self.source.windows() if self.matches(window)]
        return next((window for window in found if window.focused), found[0] if found else None)

    def activate(self, window: Window) -> bool:
        return self.source.activate(window)

    def close(self, window: Window) -> bool:
        return self.source.close(window)

    def minimize(self, window: Window) -> bool:
        return self.source.minimize(window)

    def bring_forward(self) -> Window:
        """Return the app's window in front, raising it first when another app is in front."""
        window = self.target()
        if window is None:
            raise CommandFailed(
                f"{self.app} has no open window, so nothing was done.",
                "not_found",
                fix=self._open_apps_fix(),
            )
        if window.focused:
            return window
        if not self.source.activate(window):
            raise CommandFailed(
                f"{self.app} could not be brought to the front, so nothing more was done.",
                "needs_user",
                fix=f"Bring {self.app} to the front yourself and run the task again.",
            )
        return self.target() or window

    def _open_apps_fix(self) -> str:
        names = sorted(
            {
                window.app.strip()
                for window in self.source.windows()
                if window.app.strip() and not window.own and not window.launcher
            },
            key=str.casefold,
        )
        fix = f"Open {self.app} first, or check the name given to --app."
        if names:
            fix += f" Apps with a window now: {', '.join(names)}."
        return fix


def scoped(source: WindowSource, app: str | None) -> WindowSource:
    """Return source limited to app, or source itself when no app is named."""
    return ScopedWindows(source, app) if app and app.strip() else source
