import base64
from io import BytesIO
from typing import Any

import pytest
from PIL import Image, ImageDraw

from localdive.grounding.answer import NOT_FOUND, point_from, read_answer
from localdive.grounding.deixis import build_deixis_prompt
from localdive.grounding.grounder import VLMLocator, adapter_for, clean_target, close_up
from localdive.grounding.holo import build_holo_prompt
from localdive.grounding.uitars import parse_uitars, smart_resize
from localdive.interfaces import BrainReply, Shot
from localdive.perception.windows import Window


def shot() -> Shot:
    return Shot(Image.new("RGB", (2000, 1000)), monitor=2, origin=(3840, 200), scale=2.0)


@pytest.mark.parametrize(
    "answer",
    [
        '{"x": 500, "y": 500}',
        'prefix {"x": 500, "y": 500} ignored {"x": 1, "y": 1}',
        '```json\n{"x": "500", "y": "500"}\n```',
        '{"point": [500, 500]}',
        '[{"point_2d": [500, 500], "label": "Save"}]',
        "[500, 500]",
        "(500, 500)",
        "Click(500, 500)",
        "x=500, y=500",
        "<point>500 500</point>",
        "500, 500",
        '{"x": 0.5, "y": 0.5}',
        '<think>Maybe {"x": 1, "y": 2}</think>\n{"x": 500, "y": 500}',
        "The button is in the toolbar on a grid of [0, 1000], so the answer is [500, 500].",
        '<answer>{"coordinate": [500, 500]}</answer>',
    ],
)
def test_point_is_read_from_every_common_form(answer: str) -> None:
    point = point_from(answer, shot(), (1000, 500))

    assert point.found
    assert (point.x, point.y) == (2420, 350)


def test_pixels_of_the_sent_image_are_accepted_above_the_grid() -> None:
    point = point_from('{"x": 1200, "y": 400}', shot(), (1600, 800))

    assert (point.x, point.y) == (2670, 350)


@pytest.mark.parametrize(
    "answer",
    [
        '{"box": [100, 200, 300, 400]}',
        '{"bbox_2d": [100, 200, 300, 400]}',
        '[{"box_2d": [200, 100, 400, 300], "label": "Save"}]',
        '{"x1": 100, "y1": 200, "x2": 300, "y2": 400}',
        "[100, 200, 300, 400]",
    ],
)
def test_box_becomes_position_and_size(answer: str) -> None:
    point = point_from(answer, shot(), (1000, 500))

    assert (point.x, point.y) == (2120, 250)
    assert point.box == (2020, 200, 200, 100)


@pytest.mark.parametrize(
    "answer",
    [
        '{"not_found": true}',
        '{"found": false}',
        "[-1, -1]",
        "The element is not visible in the screenshot.",
    ],
)
def test_refusal_is_not_found(answer: str) -> None:
    point = point_from(answer, shot(), (1000, 500))

    assert not point.found
    assert point.note == "The vision model does not see it on the screen."


@pytest.mark.parametrize("answer", ["", "not json at all", '{"note": "nothing"}', '{"x": 10}'])
def test_answer_without_a_position_is_shown(answer: str) -> None:
    point = point_from(answer, shot(), (1000, 500))

    assert not point.found
    assert point.note == f"The vision model gave no position: {answer or 'nothing'}"


def test_a_repeated_schema_is_not_an_answer() -> None:
    assert read_answer('{"x": {"type": "integer", "minimum": 0}} then {"x": 7, "y": 8}') == [7, 8]


def test_deixis_prompt_includes_refusal_and_holo_omits_it() -> None:
    deixis = build_deixis_prompt("Save")
    holo = build_holo_prompt("Save")

    assert "output a click position" in deixis
    assert '{"not_found": true}' in deixis
    assert "If the target is not visible" not in holo
    assert holo.endswith("Your target is:\nSave")


def test_uitars_answers_in_pixels_after_its_own_resizing() -> None:
    source = Shot(Image.new("RGB", (2000, 1000)), 2, (1920, 0), 1.0)

    assert smart_resize(500, 1000) == (504, 1008)
    for output in (
        "Thought: Click it\nAction: click(start_box='(504,252)')",
        "Action: click(point='<point>504 252</point>')",
    ):
        point = parse_uitars(output, source, (1000, 500))
        assert (point.x, point.y) == (2920, 500)
    assert not parse_uitars("Action: wait()", source, (1000, 500)).found


def test_unknown_adapter_names_the_choices() -> None:
    with pytest.raises(ValueError, match="generic-json"):
        adapter_for("nope")


@pytest.mark.parametrize(
    ("target", "cleaned"),
    [
        ("Save button at (224, 197)", "Save button"),
        ("the search box at x=100, y=200", "the search box"),
        ("Close button [12, 30, 40, 50] in the title bar", "Close button in the title bar"),
        ("'Display' entry, coordinates (0.5, 0.2)", "'Display' entry"),
        ("Dark theme option in the Appearance panel", "Dark theme option in the Appearance panel"),
        ("cell B2 (12)", "cell B2 (12)"),
        ("(100, 200)", "(100, 200)"),
    ],
)
def test_guessed_coordinates_are_dropped(target: str, cleaned: str) -> None:
    assert clean_target(target) == cleaned


class FakeBrain:
    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.calls: list[dict[str, Any]] = []

    def step(
        self,
        messages: list[dict],
        tools: list[dict],
        *,
        schema: dict[str, Any] | None = None,
        max_tokens: int | None = None,
    ) -> BrainReply:
        assert tools == []
        self.calls.append({"messages": messages, "schema": schema, "max_tokens": max_tokens})
        return BrainReply(content=self.answers.pop(0))


def test_locator_asks_once_with_schema_and_image_first() -> None:
    brain = FakeBrain('{"x": 500, "y": 500}')
    locator = VLMLocator(brain, adapter_for("deixis"), max_side=1000)

    point = locator.locate(shot(), "Save at (12, 40)")

    assert (point.x, point.y) == (2420, 350)
    assert len(brain.calls) == 1
    assert brain.calls[0]["schema"] == adapter_for("deixis").schema
    content = brain.calls[0]["messages"][0]["content"]
    assert content[0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert content[1]["text"].endswith("Your target is:\nSave")


def test_close_up_cuts_the_window_in_physical_pixels() -> None:
    source = shot()
    ImageDraw.Draw(source.image).rectangle((200, 100, 599, 299), fill="red")

    view = close_up(source, (2020, 150, 200, 100))

    assert view is not None
    assert view.image.size == (400, 200)
    assert view.image.getpixel((0, 0)) == view.image.getpixel((399, 199)) == (255, 0, 0)
    assert view.origin == (4040, 300)
    assert close_up(source, (0, 0, 100, 100)) is None


def sent_size(call: dict[str, Any]) -> tuple[int, int]:
    parts = [p for m in call["messages"] if isinstance(m["content"], list) for p in m["content"]]
    url = next(p["image_url"]["url"] for p in parts if p["type"] == "image_url")
    return Image.open(BytesIO(base64.b64decode(url.partition(",")[2]))).size


def test_first_look_is_the_enlarged_window() -> None:
    brain = FakeBrain('{"x": 500, "y": 500}')
    locator = VLMLocator(brain, adapter_for("deixis"))

    point = locator.locate(shot(), "Save", Window(1, box=(2020, 150, 200, 100)))

    assert (point.x, point.y) == (2120, 200)
    assert len(brain.calls) == 1
    assert sent_size(brain.calls[0]) == (1200, 600)


def test_whole_screen_follows_when_the_window_does_not_have_it() -> None:
    brain = FakeBrain('{"not_found": true}', '{"x": 500, "y": 500}')
    locator = VLMLocator(brain, adapter_for("deixis"), max_side=1000)

    point = locator.locate(shot(), "Save", Window(1, box=(2020, 150, 200, 100)))

    assert (point.x, point.y) == (2420, 350)
    assert max(sent_size(brain.calls[1])) == 1000


@pytest.mark.parametrize(
    "target",
    ["Safari icon in the Dock", "View menu", "Wi-Fi in the menu bar", "Edge icon on the taskbar"],
)
def test_controls_outside_of_windows_are_looked_for_on_the_whole_screen_first(target: str) -> None:
    brain = FakeBrain('{"not_found": true}', '{"x": 500, "y": 500}')
    locator = VLMLocator(brain, adapter_for("deixis"), max_side=1000)

    point = locator.locate(shot(), target, Window(1, box=(2020, 150, 200, 100)))

    assert max(sent_size(brain.calls[0])) == 1000
    assert (point.x, point.y) == (2120, 200)


def test_a_window_as_large_as_the_screen_is_looked_at_once() -> None:
    source = shot()
    brain = FakeBrain('{"not_found": true}')
    left, top = (round(side / source.scale) for side in source.origin)
    width, height = (round(side / source.scale) for side in source.image.size)

    window = Window(1, box=(left, top + 10, width, height - 10))

    assert not VLMLocator(brain, adapter_for("deixis")).locate(source, "Save", window).found
    assert len(brain.calls) == 1


def test_deixis_08b_gets_the_picture_in_a_message_before_the_question() -> None:
    brain = FakeBrain('{"x": 500, "y": 500}')
    adapter = adapter_for("deixis", "mertkayacs/deixis-0.8b:q4_k_m")

    assert VLMLocator(brain, adapter).locate(shot(), "Save").found

    image, question = brain.calls[0]["messages"]
    assert [part["type"] for part in image["content"]] == ["image_url"]
    assert question["content"].endswith("Your target is:\nSave")
    assert adapter_for("deixis", "mertkayacs/deixis-4b:q4_k_m") is adapter_for("deixis")


def test_absent_control_stays_not_found_after_both_looks() -> None:
    brain = FakeBrain('{"not_found": true}', '{"not_found": true}')
    locator = VLMLocator(brain, adapter_for("deixis"))

    assert not locator.locate(shot(), "Save", Window(1, box=(2020, 150, 200, 100))).found
    assert len(brain.calls) == 2


def test_json_grounding_rejects_non_finite_coordinates_and_keeps_valid_boundaries() -> None:
    bad_payloads = (
        '{"x": 500, "y": NaN}',
        '{"x": NaN, "y": 500}',
        '{"x1": 0, "y1": 0, "x2": NaN, "y2": 100}',
        '{"box": [0, 0, NaN, 100]}',
        '{"x": Infinity, "y": 500}',
        '{"x": -Infinity, "y": 500}',
        '{"box": [0, 0, Infinity, 100]}',
        '{"x": true, "y": 100}',
    )
    for answer in bad_payloads:
        assert read_answer(answer) is None
        for point in (
            point_from(answer, shot(), (1000, 500)),
            *(
                adapter_for(name).read(answer, shot(), (1000, 500))
                for name in ("deixis", "holo", "generic-json")
            ),
        ):
            assert not point.found
            assert point.note.startswith("The vision model gave no position:")

    deixis_min = point_from('{"x": 0, "y": 0}', shot(), (1000, 500))
    deixis_max = point_from('{"x": 1000, "y": 1000}', shot(), (1000, 500))
    deixis_box = point_from('{"box": [0, 0, 1000, 1000]}', shot(), (1000, 500))
    deixis_frac = point_from('{"x": 0.5, "y": 0.5}', shot(), (1000, 500))
    assert deixis_min.found
    assert (deixis_min.x, deixis_min.y) == (1920, 100)
    assert deixis_max.found
    assert (deixis_max.x, deixis_max.y) == (2920, 600)
    assert deixis_box.found
    assert deixis_box.box == (1920, 100, 1000, 500)
    assert deixis_frac.found
    assert (deixis_frac.x, deixis_frac.y) == (2420, 350)


def test_locate_checks_compact_dirty_focus_before_window_and_maps_coordinates() -> None:
    # 2000x1000 px at origin=(3840, 200), scale=2.0 -> desktop (1920, 100, 1000, 500)
    source = shot()
    brain = FakeBrain('{"x": 500, "y": 500}')
    window = Window(1, box=(1920, 100, 800, 450))
    focus = (2020, 150, 200, 100)  # compact 400x200 px dirty region inside window

    point = VLMLocator(brain, adapter_for("deixis")).locate(source, "Export", window, focus=focus)

    assert point.found
    assert (point.x, point.y) == (2120, 200)
    assert len(brain.calls) == 1


def test_locate_falls_back_from_dirty_focus_to_window_and_full_screen() -> None:
    source = shot()
    brain = FakeBrain('{"not_found": true}', '{"x": 500, "y": 500}')
    window = Window(1, box=(1920, 100, 600, 400))
    focus = (1940, 120, 150, 100)

    point = VLMLocator(brain, adapter_for("deixis")).locate(source, "Save", window, focus=focus)

    assert point.found
    assert (point.x, point.y) == (2220, 300)
    assert len(brain.calls) == 2


def test_locate_skips_focus_for_outside_targets_or_large_regions() -> None:
    source = shot()
    # Target explicitly outside window ("taskbar") ignores focus
    brain_outside = FakeBrain('{"x": 500, "y": 500}')
    pt_outside = VLMLocator(brain_outside, adapter_for("deixis")).locate(
        source, "taskbar icon", focus=(2020, 150, 200, 100)
    )
    assert (pt_outside.x, pt_outside.y) == (2420, 350)
    assert len(brain_outside.calls) == 1

    # Focus >= 50% of screen area is skipped
    brain_big = FakeBrain('{"x": 500, "y": 500}')
    pt_big = VLMLocator(brain_big, adapter_for("deixis")).locate(
        source, "Save", focus=(1920, 100, 800, 400)
    )
    assert (pt_big.x, pt_big.y) == (2420, 350)
    assert len(brain_big.calls) == 1


def test_qwen25_vl_adapter_parses_found_not_found_and_malformed() -> None:
    source = Shot(Image.new("RGB", (2000, 1000)), 2, (1920, 0), 1.0)
    adapter = adapter_for("qwen2.5-vl")
    assert "Locate Save" in adapter.prompt("Save")

    found = adapter.read(
        '```json\n[{"bbox_2d": [252, 126, 756, 378], "label": "Save"}]\n```',
        source,
        (1000, 500),
    )
    assert found.found
    assert (found.x, found.y) == (2920, 500)
    assert found.box == (2420, 250, 1000, 500)

    small = adapter.read(
        '[{"bbox_2d": [49, 28, 147, 84], "label": "Save"}]',
        source,
        (200, 100),
    )
    assert small.found
    assert (small.x, small.y) == (2920, 500)
    assert small.box == (2420, 250, 1000, 500)

    for refusal in ("```json\n[]\n```", "The element is not visible in the screenshot."):
        missed = adapter.read(refusal, source, (1000, 500))
        assert not missed.found
        assert missed.note == NOT_FOUND

    for bad in (
        '[{"bbox_2d": [252, 126, 756]}]',
        '[{"bbox_2d": [2000, 10, 2100, 50]}]',
        "not json",
    ):
        malformed = adapter.read(bad, source, (1000, 500))
        assert not malformed.found
        assert malformed.note.startswith("The vision model gave no position:")


def test_os_atlas_adapter_parses_found_not_found_and_malformed() -> None:
    source = Shot(Image.new("RGB", (2000, 1000)), 2, (1920, 0), 1.0)
    adapter = adapter_for("os-atlas")
    assert '"switch language"' in adapter.prompt("switch language")

    box_out = (
        "<|object_ref_start|>language switch<|object_ref_end|>"
        "<|box_start|>(576,12),(592,42)<|box_end|><|im_end|>"
    )
    found = adapter.read(box_out, source, (1000, 500))
    assert found.found
    assert (found.x, found.y) == (3088, 27)
    assert found.box == (3072, 12, 32, 30)

    pt = adapter.read("<|box_start|>(500,500)<|box_end|>", source, (1000, 500))
    assert pt.found
    assert (pt.x, pt.y) == (2920, 500)

    for refusal in (
        "<|object_ref_start|>Save<|object_ref_end|><|box_start|>not found<|box_end|>",
        "[-1, -1]",
    ):
        missed = adapter.read(refusal, source, (1000, 500))
        assert not missed.found
        assert missed.note == NOT_FOUND

    for bad in (
        "<|box_start|>(abc, def)<|box_end|>",
        "<|box_start|><|box_end|>",
        "<|box_start|>(1200,500)<|box_end|>",
        "<|box_start|>(400,400),(600",
        "<|box_start|>(400,4",
    ):
        malformed = adapter.read(bad, source, (1000, 500))
        assert not malformed.found
        assert malformed.note.startswith("The vision model gave no position:")
