"""Decide what kind of help a request wants, before anything on the screen is read."""

from localdive.agent.commands import parse
from localdive.decide.types import Decider, Question
from localdive.events import EventBus

INTENTS = {
    "act": "carry out the request on the screen",
    "show": "point at what to use without input",
    "answer": "answer with a short reply",
    "ask": "ask the user one clarifying question",
}


def route(
    request: str, context: str, decider: Decider, bus: EventBus, *, can_answer: bool = True
) -> str:
    """Return act, show, answer or ask. The instant parser decides alone when it can."""
    if steps := parse(request):
        return "show" if all(step.action == "point" for step in steps) else "act"
    intents = {
        name: text for name, text in INTENTS.items() if can_answer or name != "answer"
    }
    state: dict[str, object] = {"request": request}
    if context:
        state["conversation"] = context
    question = Question(type="choice", criteria=intents, abstain=False)
    decision = decider.decide(state, {"intent": question})
    field = decision.fields["intent"]
    bus.emit(
        "decision",
        question="intent",
        options=[
            {"value": name, "text": text, "probability": field.probs.get(name, 0.0)}
            for name, text in intents.items()
        ],
        chosen=field.value,
        confidence=field.confidence,
        calibrated=decision.calibrated,
    )
    return field.value
