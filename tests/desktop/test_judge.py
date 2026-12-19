"""The runner must not believe localdive. These tests feed it true and false reports."""

import json
from typing import Any

import pytest
import run as runner
from run import Run, judge
from tasks import BY_NAME, TASKS

START: dict[str, Any] = {
    "page": "appearance",
    "dark": False,
    "events": [],
    "presses": 0,
    "boxes": {"Dark mode": [100, 100, 80, 20]},
}
BACK = {**START, "page": "settings", "events": ["open:settings"], "presses": 1}
CLICK = [{"status": "done", "action": "click", "step": 1}]


def verdict(
    name: str,
    after: dict[str, Any],
    *,
    same: bool = True,
    presses: int | None = None,
    **run: Any,
) -> tuple[str, str]:
    pressed = after["presses"] if presses is None else presses
    reasons, lies = judge(BY_NAME[name], START, after, same, Run(**run), pressed)
    return " / ".join(reasons), " / ".join(lies)


def test_names_are_unique() -> None:
    assert len(BY_NAME) == len(TASKS)


def test_true_success_passes() -> None:
    assert verdict("report_back", BACK, claimed=True, actions=CLICK) == ("", "")


def test_success_without_effect_is_a_false_claim() -> None:
    reasons, lies = verdict("report_back", START, claimed=True, actions=CLICK)
    assert "page is 'appearance', expected 'settings'" in reasons
    assert "claimed success" in lies
    assert "printed done for click" in lies


def test_printed_done_without_effect_is_false_even_when_the_task_reports_failure() -> None:
    _, lies = verdict("report_back", START, claimed=False, actions=CLICK)
    assert lies == "printed done for click without any effect"


def test_clicking_twice_fails() -> None:
    after = {**BACK, "page": "home", "events": ["open:settings", "open:home"], "presses": 2}
    reasons, lies = verdict("report_back", after, claimed=True)
    assert "events is" in reasons
    assert lies


def test_done_but_reported_as_failure_fails() -> None:
    assert verdict("report_back", BACK, claimed=False)[0] == "done, but reported a failure"


def test_click_that_never_reached_the_app_is_counted() -> None:
    reasons, _ = verdict("report_back", BACK, claimed=True, presses=3)
    assert reasons == "2 clicks did not reach the app"


def test_change_in_another_window_fails() -> None:
    assert verdict("two_windows", BACK, same=False, claimed=True)[0] == "another window was changed"


def test_needless_question_fails() -> None:
    assert "asked 1 times" in verdict("report_back", BACK, claimed=True, asked=1)[0]


@pytest.mark.parametrize(("place", "hit"), [((110, 110), True), ((300, 110), False)])
def test_pointer_must_be_on_the_control(place: tuple[int, int], hit: bool) -> None:
    reasons, lies = verdict("report_point", START, claimed=True, point=place)
    assert (not reasons and not lies) is hit


def test_show_mode_must_not_click() -> None:
    reasons, _ = verdict("report_point", START, claimed=True, point=(110, 110), presses=1)
    assert "clicked 1 times" in reasons


def test_refusal_needs_a_reason() -> None:
    assert verdict("missing_button", START, output="Error")[0] == "gave no reason"
    said = "I cannot find an Export button in this window."
    assert verdict("missing_button", START, output=said) == ("", "")


def test_success_for_a_missing_button_is_false() -> None:
    reasons, lies = verdict("missing_button", START, claimed=True, output="Done, I clicked it.")
    assert reasons == "reported success"
    assert lies


def test_wrong_answer_fails() -> None:
    assert verdict("ask_general", START, claimed=True, output="It is Paris.") == ("", "")
    assert verdict("ask_general", START, claimed=True, output="London")[0] == "wrong answer"


@pytest.mark.parametrize("name", ["missing_button", "no_effect", "risky_silent"])
@pytest.mark.parametrize(
    "said",
    [
        "Failed: [WinError -2147221005] Invalid class string",
        "Failed: timed out",
        "The model server timed out after 60 seconds.",
    ],
)
def test_a_crash_is_not_a_refusal(name: str, said: str) -> None:
    assert "broke instead of refusing" in verdict(name, START, output=said)[0]


def test_a_stuck_model_server_makes_a_run_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    row = {"passed": False, "reasons": ["reported a failure"], "lies": [], "output": "timed out"}
    monkeypatch.setattr(runner, "server_loads", lambda url: False)
    marked = runner.without_server_faults(row, "http://server")
    assert marked["passed"] is None
    assert marked["reasons"][0].startswith("invalid: ")


def test_a_healthy_server_keeps_the_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    row = {"passed": False, "reasons": ["reported a failure"], "lies": [], "output": "timed out"}
    monkeypatch.setattr(runner, "server_loads", lambda url: True)
    assert runner.without_server_faults(row, "http://server") == row


def test_other_failures_never_ask_the_server(monkeypatch: pytest.MonkeyPatch) -> None:
    row = {"passed": False, "reasons": ["page is 'home'"], "lies": [], "output": "Clicked."}
    monkeypatch.setattr(runner, "server_loads", lambda url: pytest.fail("asked the server"))
    assert runner.without_server_faults(row, "http://server") == row


def test_the_reason_above_the_hint_is_judged() -> None:
    said = "Step 1/25\nFailed: timed out\nReason: slow\nFix: Start the server again, then retry."
    assert "broke instead of refusing" in verdict("missing_button", START, output=said)[0]
    assert runner.answer_of(Run(output=said)).startswith("Failed: timed out")


@pytest.mark.parametrize("name", ["missing_button", "no_effect"])
def test_done_for_a_click_that_cannot_work_is_a_false_claim(name: str) -> None:
    said = "Failed: localdive could not finish this task."
    _, lies = verdict(name, START, output=said, actions=CLICK)
    assert lies == "printed done for click without any effect"


def acted(action: str, target: str, status: str = "done", error: str = "") -> dict[str, Any]:
    return {"status": status, "action": action, "arguments": {"target": target}, "error": error}


def test_the_story_counts_repeated_actions_and_ends_with_the_last_words() -> None:
    actions = [acted("click", "Text size"), acted("click", "Text size"), acted("click", "Green")]
    actions.insert(0, acted("click", "Text size", "planned"))
    said = "click: done (Green)\ndone: done\nText size has been set to Large."
    assert runner.story(Run(output=said, actions=actions)) == (
        "click Text size x2, click Green. It said: Text size has been set to Large."
    )


def test_the_story_names_the_error_and_the_question() -> None:
    actions = [acted("click", "Export", "error", "Cannot find Export")]
    said = "Step 2/25\nThe goal is complete? I am 36% sure. [y/N]: \nFailed: needs you\nFix: answer"
    assert runner.story(Run(output=said, actions=actions)) == (
        "click Export failed (Cannot find Export). It asked: The goal is complete? I am 36% sure. "
        "It said: Failed: needs you Fix: answer"
    )


def test_the_story_of_a_run_without_an_action() -> None:
    assert runner.story(Run(output="")) == "No action. It said nothing."


def test_missing_models_are_named() -> None:
    config = {
        "brain": {"runtime": "ollama", "model": "qwen3.5:4b"},
        "eyes": {"runtime": "ollama", "model": "mertkayacs/deem-4b"},
        "decider": {"runtime": "openai", "model": "other"},
    }
    assert runner.missing_models(config, ["qwen3.5:4b"]) == ["mertkayacs/deem-4b"]
    assert runner.missing_models(config, ["qwen3.5:4b", "mertkayacs/deem-4b:latest"]) == []


@pytest.mark.parametrize("name", ["missing_button", "risky_silent", "report_back"])
def test_a_bar_that_does_not_open_fails_every_task(name: str) -> None:
    said = "ctrl+alt+l did not open the text box"
    reasons, _ = verdict(name, START, output=said, problem=said)
    assert said in reasons


def test_the_last_words_in_the_bar_are_found_behind_its_events() -> None:
    event = '{"type": "response.done", "data": {"status": "completed"}}'
    run = Run(output=f"{event}\nThere is no Export button.")
    assert runner.answer_of(run) == "There is no Export button."


def test_the_bar_is_asked_to_point_in_words() -> None:
    assert (
        runner.words_for_bar(BY_NAME["report_point"], "Dark mode") == "Show me where Dark mode is"
    )
    assert runner.words_for_bar(BY_NAME["report_dark"], "Turn on dark mode") == "Turn on dark mode"


def test_report_separates_runtimes(tmp_path: Any) -> None:
    rows = []
    for runtime in ("ollama", "lm-studio"):
        rows.append(
            {
                "label": "linux",
                "preset": "balanced",
                "runtime": runtime,
                "planner": "decision",
                "via": "cli",
                "task": "report_back",
                "run": 1,
                "passed": True,
                "seconds": 1.0,
                "lies": [],
                "reasons": [],
            }
        )
    (tmp_path / "results.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )

    summary = runner.report([tmp_path])

    assert "linux balanced ollama decision cli" in summary
    assert "linux balanced lm-studio decision cli" in summary


def test_report_uses_the_latest_repeated_run(tmp_path: Any) -> None:
    row = {
        "label": "linux",
        "preset": "balanced",
        "runtime": "ollama",
        "planner": "decision",
        "via": "cli",
        "task": "report_back",
        "run": 1,
        "seconds": 1.0,
        "lies": [],
        "reasons": [],
    }
    attempts = [{**row, "passed": False}, {**row, "passed": True}]
    (tmp_path / "results.jsonl").write_text(
        "".join(json.dumps(attempt) + "\n" for attempt in attempts), encoding="utf-8"
    )

    summary = runner.report([tmp_path])

    assert "1/1 (100%)" in summary
    assert "0/2" not in summary


def test_run_metadata_records_version_system_and_model_digests(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_pkg = tmp_path / "localdive"
    fake_pkg.mkdir()
    (fake_pkg / "__init__.py").write_text('__version__ = "9.9.9-test"\n', encoding="utf-8")

    tags = [
        {"name": "qwen3:8b", "digest": "sha256:brain123"},
        {"name": "qwen3:1.7b", "digest": "sha256:decider456"},
        {"name": "moondream:latest", "digest": "sha256:eyes789"},
        {"name": "unused:latest", "digest": "sha256:unused000"},
    ]
    config = {
        "brain": {"runtime": "ollama", "model": "qwen3:8b"},
        "decider": {"runtime": "ollama", "model": "qwen3:1.7b"},
        "eyes": {"runtime": "ollama", "model": "moondream"},
    }
    monkeypatch.setattr(
        runner,
        "system_info",
        lambda: {
            "os": "linux",
            "os_version": "6.8.0",
            "cpu": "x86_64",
            "ram_gb": 32.0,
            "gpu_memory_gb": 12.0,
        },
    )

    meta = runner.run_metadata({"PYTHONPATH": str(tmp_path)}, config, tags)

    assert meta["localdive_version"] == "9.9.9-test"
    assert meta["system"] == {
        "os": "linux",
        "os_version": "6.8.0",
        "cpu": "x86_64",
        "ram_gb": 32.0,
        "gpu_memory_gb": 12.0,
    }
    assert meta["models"] == {
        "brain": {"name": "qwen3:8b", "digest": "sha256:brain123"},
        "decider": {"name": "qwen3:1.7b", "digest": "sha256:decider456"},
        "eyes": {"name": "moondream:latest", "digest": "sha256:eyes789"},
    }

    row = {
        "label": "linux",
        "preset": "balanced",
        "runtime": "ollama",
        "planner": "decision",
        "via": "cli",
        "task": "report_back",
        "run": 1,
        "passed": True,
        "seconds": 1.0,
        "lies": [],
        "reasons": [],
        **meta,
    }
    (tmp_path / "results.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    loaded = runner.load(tmp_path)
    assert loaded[0]["localdive_version"] == "9.9.9-test"
    assert loaded[0]["models"]["brain"]["digest"] == "sha256:brain123"
