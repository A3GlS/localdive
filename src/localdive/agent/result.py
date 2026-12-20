"""How a task ended, in the same form for every caller."""

from dataclasses import dataclass

from localdive.interfaces import ModelError
from localdive.safety.killswitch import StoppedError


class ConfirmationUnavailable(RuntimeError):
    """The user has to decide, and nobody can be asked. fix says how to make it possible."""

    def __init__(self, message: str, fix: str = "") -> None:
        super().__init__(message)
        self.fix = fix


class CommandFailed(RuntimeError):
    """A command could not be done: what happened, a code, why, and what the user can do."""

    def __init__(self, error: str, code: str, reason: str = "", fix: str = "") -> None:
        super().__init__(error)
        self.code = code
        self.reason = reason
        self.fix = fix


@dataclass(frozen=True)
class AgentResult:
    """code is done, not_found, unverified, needs_user, declined, model_error, stopped or limit.

    It is error when none of these fits. fix tells the user what to do next.
    """

    ok: bool
    summary: str
    steps: int
    reason: str = ""
    code: str = ""
    fix: str = ""


def declined(steps: int, reason: str = "") -> AgentResult:
    summary = "You said no, so nothing more was done."
    return AgentResult(False, summary, steps, reason, "declined")


def time_limit(steps: int, seconds: float) -> AgentResult:
    """A task that ran out of its max_seconds. steps counts the steps it finished."""
    return AgentResult(
        False,
        f"Reached the {seconds:g}-second limit",
        steps,
        code="limit",
        fix="Split the task into smaller commands, or raise max_seconds.",
    )


def failure(error: Exception, steps: int = 0) -> AgentResult:
    text = str(error) or type(error).__name__
    if isinstance(error, StoppedError):
        return AgentResult(False, "Task stopped", steps, code="stopped")
    if isinstance(error, CommandFailed):
        return AgentResult(False, text, steps, error.reason, error.code, error.fix)
    if isinstance(error, ConfirmationUnavailable):
        summary = "localdive needs your answer to go on, and nothing more was done."
        return AgentResult(False, summary, steps, str(error), "needs_user", error.fix)
    if isinstance(error, ModelError):
        return AgentResult(False, text, steps, code="model_error", fix=error.fix)
    # Without the permission of the system there is no mouse, no keyboard and no picture.
    code = "needs_user" if isinstance(error, PermissionError) else "error"
    return AgentResult(False, text, steps, code=code)
