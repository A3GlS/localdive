"""Tool handlers: argument mapping, validation and the error contract."""

from __future__ import annotations

import json
import sys

import pytest


def call(plugin, name, args):
    payload = json.loads(plugin.tools.HANDLERS[name](args))
    assert isinstance(payload, dict) and isinstance(payload["ok"], bool)
    return payload


def test_screenshot_defaults(plugin, fake_api):
    assert call(plugin, "localdive_screenshot", {}) == {
        "ok": True,
        "result": {"called": "screenshot", "kwargs": {"monitor": None, "max_side": 1280}},
    }
    assert fake_api == [("screenshot", {"monitor": None, "max_side": 1280})]


def test_screenshot_one_monitor(plugin, fake_api):
    call(plugin, "localdive_screenshot", {"monitor": 1, "max_side": 640})
    assert fake_api == [("screenshot", {"monitor": 1, "max_side": 640})]


def test_locate(plugin, fake_api):
    call(plugin, "localdive_locate", {"target": "the blue Send button"})
    assert fake_api == [("locate", {"target": "the blue Send button"})]


def test_locate_needs_a_target(plugin, fake_api):
    payload = call(plugin, "localdive_locate", {})
    assert payload["ok"] is False and "target is required" in payload["error"]
    assert fake_api == []


def test_click_by_target(plugin, fake_api):
    call(plugin, "localdive_click", {"target": "File menu", "button": "right", "double": True})
    assert fake_api == [("click", {"target": "File menu", "button": "right", "double": True})]


def test_click_by_coordinates(plugin, fake_api):
    call(plugin, "localdive_click", {"x": 100, "y": 250})
    assert fake_api == [("click", {"x": 100, "y": 250, "button": "left", "double": False})]


def test_click_needs_a_target_or_both_coordinates(plugin, fake_api):
    for args in ({}, {"x": 10}, {"y": 10}):
        payload = call(plugin, "localdive_click", args)
        assert payload["ok"] is False and "give a target" in payload["error"]
    assert fake_api == []


def test_click_rejects_unknown_button(plugin, fake_api):
    payload = call(plugin, "localdive_click", {"target": "Send", "button": "thumb"})
    assert payload["ok"] is False and "button must be one of" in payload["error"]
    assert fake_api == []


def test_type_text(plugin, fake_api):
    call(plugin, "localdive_type", {"text": "hello"})
    assert fake_api == [("type_text", {"text": "hello", "target": None, "enter": False})]
    fake_api.clear()
    call(plugin, "localdive_type", {"text": "hello", "target": "search field", "enter": True})
    assert fake_api == [("type_text", {"text": "hello", "target": "search field", "enter": True})]


def test_type_text_keeps_whitespace_exactly(plugin, fake_api):
    call(plugin, "localdive_type", {"text": "  two  spaces\n"})
    assert fake_api == [("type_text", {"text": "  two  spaces\n", "target": None, "enter": False})]


def test_press_keys(plugin, fake_api):
    call(plugin, "localdive_keys", {"keys": ["ctrl", " s "]})
    assert fake_api == [("press_keys", {"keys": ["ctrl", "s"]})]


@pytest.mark.parametrize(
    "args",
    [
        {},
        {"keys": []},
        {"keys": "ctrl+s"},
        {"keys": ["ctrl", ""]},
        {"keys": ["ctrl", 1]},
    ],
)
def test_press_keys_rejects_bad_lists(plugin, fake_api, args):
    payload = call(plugin, "localdive_keys", args)
    assert payload["ok"] is False and "keys" in payload["error"]
    assert fake_api == []


def test_scroll_defaults_and_target(plugin, fake_api):
    call(plugin, "localdive_scroll", {"direction": "down"})
    assert fake_api == [("scroll", {"direction": "down", "amount": 5, "target": None})]
    fake_api.clear()
    call(plugin, "localdive_scroll", {"direction": "up", "amount": 3, "target": "sidebar"})
    assert fake_api == [("scroll", {"direction": "up", "amount": 3, "target": "sidebar"})]


def test_scroll_rejects_bad_direction_and_amount(plugin, fake_api):
    assert call(plugin, "localdive_scroll", {"direction": "sideways"})["ok"] is False
    assert call(plugin, "localdive_scroll", {"direction": "down", "amount": 0})["ok"] is False
    assert fake_api == []


def test_open(plugin, fake_api):
    call(plugin, "localdive_open", {"what": "https://example.com"})
    assert fake_api == [("open", {"what": "https://example.com"})]


def test_point(plugin, fake_api):
    call(plugin, "localdive_point", {"target": "the Settings icon", "note": "Click it once."})
    assert fake_api == [("point", {"target": "the Settings icon", "note": "Click it once."})]


def test_say(plugin, fake_api):
    call(plugin, "localdive_say", {"text": "Done."})
    assert fake_api == [("say", {"text": "Done."})]


def test_listen(plugin, fake_api):
    call(plugin, "localdive_listen", {})
    assert fake_api == [("listen", {"seconds": 8.0})]
    fake_api.clear()
    call(plugin, "localdive_listen", {"seconds": 3})
    assert fake_api == [("listen", {"seconds": 3.0})]


def test_listen_rejects_out_of_range(plugin, fake_api):
    assert call(plugin, "localdive_listen", {"seconds": 0.1})["ok"] is False
    assert fake_api == []


def test_run_task(plugin, fake_api):
    call(plugin, "localdive_run_task", {"goal": "open the report"})
    assert fake_api == [("run_task", {"goal": "open the report", "mode": "do", "max_steps": 25})]
    fake_api.clear()
    call(
        plugin,
        "localdive_run_task",
        {"goal": "show me the export", "mode": "show", "max_steps": 10},
    )
    assert fake_api == [
        ("run_task", {"goal": "show me the export", "mode": "show", "max_steps": 10})
    ]
    fake_api.clear()
    call(plugin, "localdive_run_task", {"goal": "what is open", "mode": "auto"})
    assert fake_api == [("run_task", {"goal": "what is open", "mode": "auto", "max_steps": 25})]


def test_run_task_rejects_bad_mode(plugin, fake_api):
    assert call(plugin, "localdive_run_task", {"goal": "x", "mode": "click"})["ok"] is False
    assert fake_api == []


def test_status(plugin, fake_api):
    call(plugin, "localdive_status", {})
    assert fake_api == [("status", {})]


def test_api_exceptions_become_error_json(plugin, fake_api):
    def boom(**kwargs):
        raise RuntimeError("grounder offline")

    fake_api_module = sys.modules["localdive.api"]
    fake_api_module.locate = boom
    payload = call(plugin, "localdive_locate", {"target": "Send"})
    assert payload == {"ok": False, "error": "grounder offline"}


def test_not_implemented_still_reports_an_error(plugin, fake_api):
    def stub(**kwargs):
        raise NotImplementedError

    sys.modules["localdive.api"].status = stub
    payload = call(plugin, "localdive_status", {})
    assert payload == {"ok": False, "error": "NotImplementedError"}


def test_missing_localdive_names_the_install_command(plugin, monkeypatch):
    monkeypatch.setitem(sys.modules, "localdive", None)
    payload = call(plugin, "localdive_status", {})
    assert payload == {
        "ok": False,
        "error": "localdive is unavailable. Install: https://github.com/EschatiaLabs/localdive#install",
    }


def test_non_object_arguments_are_rejected(plugin, fake_api):
    payload = json.loads(plugin.tools.HANDLERS["localdive_status"](None))
    assert payload == {"ok": False, "error": "tool arguments must be an object"}
    assert fake_api == []


def test_extra_hermes_context_keywords_are_ignored(plugin, fake_api):
    payload = json.loads(
        plugin.tools.HANDLERS["localdive_status"]({}, task_id="t1", session_id="s1")
    )
    assert payload["ok"] is True
    assert fake_api == [("status", {})]
