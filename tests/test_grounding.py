from typing import Any

from PIL import Image

from localdive.grounding.deixis import build_deixis_prompt, parse_deixis
from localdive.grounding.generic_json import parse_generic_json
from localdive.grounding.grounder import VLMLocator, adapter_for
from localdive.grounding.holo import build_holo_prompt, parse_holo
from localdive.grounding.uitars import parse_uitars, smart_resize
from localdive.interfaces import BrainReply, Shot


def shot() -> Shot:
    return Shot(Image.new("RGB", (2000, 1000)), monitor=2, origin=(3840, 200), scale=2.0)


def test_deixis_normalized_point_on_retina_second_monitor() -> None:
    point = parse_deixis('prefix {"x": 500, "y": 500} ignored', shot(), (1000, 500))

    assert point.found
    assert (point.x, point.y) == (2420, 350)


def test_deixis_box_not_found_and_malformed() -> None:
    boxed = parse_deixis('{"box": [100, 200, 300, 400]}', shot(), (1000, 500))
    missing = parse_deixis('{"not_found": true}', shot(), (1000, 500))
    malformed = parse_deixis("Click(500, 500)", shot(), (1000, 500))

    assert (boxed.x, boxed.y) == (2120, 250)
    assert boxed.box == (2020, 200, 2220, 300)
    assert not missing.found
    assert not malformed.found


def test_deixis_prompt_includes_refusal_and_holo_omits_it() -> None:
    deixis = build_deixis_prompt("Save")
    holo = build_holo_prompt("Save")

    assert "output a click position" in deixis
    assert '{"not_found": true}' in deixis
    assert "If the target is not visible" not in holo
    assert holo.endswith("Your target is:\nSave")


def test_holo_uses_same_normalized_json() -> None:
    point = parse_holo('{"x": 250, "y": 750}', shot(), (1000, 500))
    assert (point.x, point.y) == (2170, 475)


def test_generic_json_absolute_image_coordinates() -> None:
    point = parse_generic_json('{"x": 250, "y": 100}', shot(), (1000, 500))
    missing = parse_generic_json('{"found": false}', shot(), (1000, 500))

    assert (point.x, point.y) == (2170, 200)
    assert not missing.found


def test_uitars_current_absolute_coordinates() -> None:
    source = Shot(Image.new("RGB", (2240, 1120)), 2, (3840, 0), 2.0)
    output = "Thought: Click it\nAction: click(start_box='(560,280)')"

    point = parse_uitars(output, source, (1120, 560))

    assert (point.x, point.y) == (2480, 280)


def test_uitars_point_syntax_and_smart_resize() -> None:
    source = Shot(Image.new("RGB", (2000, 1000)), 2, (1920, 0), 1.0)
    output = "Action: click(point='<point>504 252</point>')"

    assert smart_resize(500, 1000) == (504, 1008)
    point = parse_uitars(output, source, (1000, 500))
    assert (point.x, point.y) == (2920, 500)


def test_uitars_legacy_normalized_coordinates_and_malformed() -> None:
    point = parse_uitars(
        "Action: click(start_box='(500,500)')",
        shot(),
        (1000, 500),
        coordinate_mode="normalized",
    )
    malformed = parse_uitars("Action: explode(start_box='(1,2)')", shot(), (1000, 500))

    assert (point.x, point.y) == (2420, 350)
    assert not malformed.found


class FakeBrain:
    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []

    def step(self, messages: list[dict], tools: list[dict]) -> BrainReply:
        self.messages = messages
        assert tools == []
        return BrainReply(content='{"x": 500, "y": 500}')


def test_vlm_locator_downscales_before_grounding() -> None:
    brain = FakeBrain()
    locator = VLMLocator(brain, adapter_for("deixis"), max_side=1000)

    point = locator.locate(shot(), "Save")

    assert (point.x, point.y) == (2420, 350)
    content = brain.messages[0]["content"]
    assert content[0]["type"] == "image_url"
    assert content[0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert content[1]["type"] == "text"
    assert "Save" in content[1]["text"]


def test_generic_json_rejects_malformed_or_incomplete_coordinates() -> None:
    for answer in ("not json at all", '{"note": "nothing"}', '{"x": 10}', '{"y": 20}'):
        point = parse_generic_json(answer, shot(), (1000, 500))

        assert not point.found
        assert point.note == "Malformed grounding output"


def test_holo_maps_box_and_distinguishes_missing_from_malformed() -> None:
    boxed = parse_holo('{"box": [100, 200, 300, 400]}', shot(), (1000, 500))
    missing = parse_holo('{"not_found": true}', shot(), (1000, 500))
    malformed = parse_holo("not a point", shot(), (1000, 500))

    assert boxed.found
    assert (boxed.x, boxed.y) == (2120, 250)
    assert boxed.box == (2020, 200, 2220, 300)
    assert not missing.found
    assert not malformed.found
    assert malformed.note == "Malformed grounding output"
