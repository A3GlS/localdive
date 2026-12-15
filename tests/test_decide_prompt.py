from __future__ import annotations

import pytest

from localdive.decide.prompt import (
    DECISION_TOKEN,
    UNKNOWN_TEXT,
    compile_request,
    render_prompt,
)
from localdive.decide.types import Question


def test_render_prompt_matches_jev_chatml() -> None:
    compiled = compile_request(
        {"window": "Editor", "unsaved": True},
        {
            "action": Question(
                type="choice",
                criteria={"click": "Click the button", "answer": "Reply with text"},
            ),
            "rating": Question(type="score", criteria=["Low", "High"]),
            "approved": Question(type="noul"),
        },
    )

    expected = (
        "<|im_start|>system\n"
        "You are a careful decision assistant. Use the state and decision schema in the user "
        "message to make the requested decisions. For every field, choose exactly one answer "
        "symbol (e.g. A, B, C, ...) from its listed options and return one valid JSON object "
        "mapping each field name to its chosen symbol. Use the field names and symbols exactly "
        "as given. Do not include explanations, Markdown, or extra text.<|im_end|>\n"
        "<|im_start|>user\n"
        "Return one answer for every field using the supplied answer symbols.\n\n"
        "## State\n"
        "{\n"
        '  "window": "Editor",\n'
        '  "unsaved": true\n'
        "}\n"
        "## Decision schema\n"
        "action: \n"
        "    A = click: Click the button\n"
        "    B = answer: Reply with text\n"
        "    C = unknown: The state does not contain enough information to decide.\n"
        "rating: \n"
        "    A = 0: Low\n"
        "    B = 1: High\n"
        "    C = unknown: The state does not contain enough information to decide.\n"
        "approved: \n"
        "    A = no: The answer is no (negative, or disagree with the claim).\n"
        "    B = yes: The answer is yes (affirmative, or align with the claim).<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n"
        "\n</think>\n\n"
        "{\n"
        '    "action": "<decision>",\n'
        '    "rating": "<decision>",\n'
        '    "approved": "<decision>"\n'
        "}<|im_end|>\n"
    )
    assert render_prompt(compiled) == expected


@pytest.mark.parametrize("language", ["en", "tr", "de"])
def test_unknown_text_uses_requested_language(language: str) -> None:
    compiled = compile_request(
        {}, {"field": Question(type="choice", criteria={"a": "A"})}, language=language
    )

    assert UNKNOWN_TEXT[language] in compiled.messages[1]["content"]


def test_question_and_global_abstain_flags() -> None:
    questions = {
        "skip": Question(type="choice", criteria={"a": "A"}, abstain=False),
        "unknown": Question(type="choice", criteria={"b": "B"}),
    }

    compiled = compile_request({}, questions)
    assert compiled.fields[0].values == ["a"]
    assert compiled.fields[1].values == ["b", "unknown"]

    without_unknown = compile_request({}, questions, abstain=False)
    assert without_unknown.fields[1].values == ["b"]


def test_reserved_marker_is_rejected_in_state_and_schema() -> None:
    with pytest.raises(ValueError, match="reserved <decision> marker"):
        compile_request(
            {"text": DECISION_TOKEN},
            {"field": Question(type="choice", criteria={"a": "A"})},
        )

    with pytest.raises(ValueError, match="reserved <decision> marker"):
        compile_request(
            {},
            {"field": Question(type="choice", criteria={"a": DECISION_TOKEN})},
        )


def test_invalid_questions_are_rejected() -> None:
    with pytest.raises(ValueError, match="questions must be a non-empty object"):
        compile_request({}, {})
    with pytest.raises(ValueError, match="choice criteria must be a non-empty object"):
        compile_request({}, {"field": Question(type="choice", criteria={})})
    with pytest.raises(ValueError, match="score criteria must list at least two levels"):
        compile_request({}, {"field": Question(type="score", criteria=["only"])})


def test_open_prompt_stops_before_answer_tail() -> None:
    compiled = compile_request({}, {"field": Question(type="noul")})

    assert render_prompt(compiled, close=False).endswith("<|im_start|>assistant\n<think>\n")
