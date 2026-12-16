"""How a task ended, in the same form for every caller."""

from dataclasses import dataclass

from localdive.interfaces import ModelError
from localdive.safety.killswitch import StoppedError


class ConfirmationUnavailable(RuntimeError):
    """The user has to decide, and nobody can be asked."""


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


def failure(error: Exception, steps: int = 0) -> AgentResult:
    text = str(error) or type(error).__name__
    if isinstance(error, StoppedError):
        return AgentResult(False, "Task stopped", steps, code="stopped")
    if isinstance(error, ConfirmationUnavailable):
        summary = "localdive needs your answer to go on, and nothing more was done."
        return AgentResult(False, summary, steps, str(error), "needs_user")
    if isinstance(error, ModelError):
        return AgentResult(False, text, steps, code="model_error", fix=error.fix)
    return AgentResult(False, text, steps, code="error")
