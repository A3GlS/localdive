from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from localdive.decide.calibrate import load_calibration, rescale, temperature_for
from localdive.decide.readout import answer_logits, softmax

FIXTURES = Path(__file__).parent / "fixtures" / "decide"


def _fixture(name: str) -> dict[str, object]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_completions_shape_and_missing_symbols() -> None:
    response = _fixture("openai_completions.json")

    row = answer_logits(["A", "B", "C", "D"], response)

    assert row == [-0.1, -1.5, -2.5, -3.5]
    weights = [math.exp(value - row[0]) for value in row]
    assert softmax(row) == pytest.approx([value / sum(weights) for value in weights])
    assert sum(softmax(row)) == pytest.approx(1.0)


def test_chat_shape() -> None:
    response = {
        "choices": [
            {
                "logprobs": {
                    "content": [
                        {
                            "top_logprobs": [
                                {"token": "A", "logprob": -0.25},
                                {"token": "B", "logprob": -1.25},
                            ]
                        }
                    ]
                }
            }
        ]
    }

    assert answer_logits(["A", "B", "C"], response) == [-0.25, -1.25, -2.25]


def test_ollama_shape() -> None:
    response = _fixture("ollama_generate.json")

    assert answer_logits(["A", "B", "C", "D"], response) == [-0.1, -1.5, -2.5, -3.5]


def test_no_legal_answer_logits_is_an_error() -> None:
    response = _fixture("openai_completions.json")

    with pytest.raises(RuntimeError, match="no legal answer logits"):
        answer_logits(["X", "Y"], response)
    with pytest.raises(RuntimeError, match="no legal answer logits.*null"):
        answer_logits(["A"], {"choices": [{"logprobs": None}]})


def test_builtin_calibration_group_fallbacks() -> None:
    calibration = load_calibration("builtin:deem-4b")

    assert calibration is not None
    assert calibration["fitted_on"] == "JevAlt held-out decision data, 3224 rows"
    assert calibration["auto_threshold"] == {"choice": 0.5, "noul": 0.0, "score": 0.0}
    assert temperature_for(calibration, "choice", "en") == 1.0508
    assert temperature_for(calibration, "choice", "tr") == 1.1628
    assert temperature_for(calibration, "score", "tr") == 1.0696
    assert temperature_for(calibration, "other", "en") == 1.1004
    assert temperature_for(None, "choice", "en") == 1.0


def test_builtin_karar_calibration() -> None:
    calibration = load_calibration("builtin:karar-4b")

    assert calibration is not None
    assert calibration["fitted_on"] == "JevAlt held-out decision data, 3224 rows"
    assert calibration["auto_threshold"] == {"choice": 0.0, "noul": 0.05, "score": 0.2}
    assert temperature_for(calibration, "choice", "tr") == 1.1066
    assert temperature_for(calibration, "noul", "tr") == 1.0049


def test_builtin_wahler_calibration() -> None:
    calibration = load_calibration("builtin:wahler-4b")

    assert calibration is not None
    assert calibration["fitted_on"] == "JevAlt held-out decision data, 3224 rows"
    assert calibration["auto_threshold"] == {"choice": 0.25, "noul": 0.0, "score": 0.0}
    assert temperature_for(calibration, "choice", "de") == 1.1128
    assert temperature_for(calibration, "noul", "de") == 1.2321


def test_rescale_applies_temperature_and_preserves_argmax() -> None:
    probs = [0.7, 0.2, 0.1]
    logs = [math.log(prob) / 2.0 for prob in probs]
    weights = [math.exp(value - logs[0]) for value in logs]

    scaled = rescale(probs, 2.0)

    assert scaled == pytest.approx([value / sum(weights) for value in weights])
    assert sum(scaled) == pytest.approx(1.0)
    assert scaled.index(max(scaled)) == probs.index(max(probs))


def test_calibration_file_and_unknown_builtin(tmp_path: Path) -> None:
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps({"temperatures": {"default": 1.25}}), encoding="utf-8")

    assert load_calibration(path) == {"temperatures": {"default": 1.25}}
    with pytest.raises(ValueError, match="unknown built-in calibration"):
        load_calibration("builtin:missing")
