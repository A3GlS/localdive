from pathlib import Path
from typing import Any

import pytest
import tomli_w
import tomllib

from localdive import config as config_module
from localdive.config import (
    find_model,
    load_config,
    profile_config,
    resolve_decider,
    resolve_model,
    save_config,
)


def old_file(path: Path, **changes: dict[str, Any]) -> Path:
    """A file as localdive 0.1.0 saved it: every value written out, decider included."""
    config = profile_config("balanced")
    config["decider"] = {"runtime": "ollama", "model": "qwen3.5:4b"}
    for section, values in changes.items():
        config[section].update(values)
    path.write_text(tomli_w.dumps(config), encoding="utf-8")
    return path


def test_the_decider_follows_the_brain_to_another_runtime(tmp_path: Path) -> None:
    brain = {"runtime": "lmstudio", "model": "my-model", "base_url": "http://127.0.0.1:4321/v1"}

    config = load_config(old_file(tmp_path / "config.toml", brain=brain))

    decider = resolve_decider(config)
    assert decider["runtime"] == "lmstudio"
    assert decider["model"] == "my-model"
    assert decider["base_url"] == "http://127.0.0.1:4321/v1"


def test_a_decider_chosen_by_the_user_stays(tmp_path: Path) -> None:
    path = old_file(tmp_path / "config.toml", decider={"model": "mertkayacs/deem-4b"})
    assert resolve_decider(load_config(path))["model"] == "mertkayacs/deem-4b"

    on_lmstudio = {"brain": {"runtime": "lmstudio", "model": "m"}, "decider": "deem-4b"}
    assert resolve_decider(on_lmstudio) == {
        "runtime": "lmstudio",
        "model": "deem-4b",
        "calibration": "builtin:deem-4b",
        "prompt": "jev",
    }


def test_a_dict_decider_keeps_its_catalog_defaults() -> None:
    decider = resolve_decider(
        {"decider": {"model": "mertkayacs/deem-4b", "prompt": "chat"}}
    )

    assert decider == {
        "runtime": "ollama",
        "model": "mertkayacs/deem-4b",
        "calibration": "builtin:deem-4b",
        "prompt": "chat",
    }


def test_a_new_catalog_default_reaches_users_who_never_changed_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unchanged = old_file(tmp_path / "unchanged.toml", brain={"timeout": 12})
    chosen = old_file(tmp_path / "chosen.toml", brain={"model": "other:7b"})
    catalog = config_module.available_profiles()
    catalog["balanced"]["brain"].update(model="new:4b", replaces=["qwen3.5:4b"])
    monkeypatch.setattr(config_module, "_profile_data", lambda: catalog)

    config = load_config(unchanged)
    assert config["brain"]["model"] == "new:4b"
    assert config["brain"]["timeout"] == 12
    assert resolve_decider(config)["model"] == "new:4b"
    assert load_config(chosen)["brain"]["model"] == "other:7b"


def test_saving_keeps_only_what_differs_from_the_profile(tmp_path: Path) -> None:
    config = profile_config("tiny")
    config["max_side"] = 640
    config["eyes"]["model"] = "my-eyes"

    path = save_config(config, tmp_path / "config.toml")

    with path.open("rb") as handle:
        stored = tomllib.load(handle)
    assert stored == {"profile": "tiny", "max_side": 640, "eyes": {"model": "my-eyes"}}
    assert load_config(path) == config


def test_saving_never_stores_a_literal_api_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = profile_config("tiny")
    config["brain"]["api_key"] = "sk-super-secret"
    config["brain"]["api_key_env"] = "TEST_KEY_VAR"

    path = save_config(config, tmp_path / "config.toml")

    with path.open("rb") as handle:
        stored = tomllib.load(handle)
    assert "api_key" not in stored.get("brain", {})
    assert stored["brain"]["api_key_env"] == "TEST_KEY_VAR"
    assert "sk-super-secret" not in path.read_text(encoding="utf-8")
    assert "api_key_env" in capsys.readouterr().err


def test_roles_with_the_same_model_share_the_context() -> None:
    config = profile_config("balanced")
    assert resolve_model(config, "brain")["context"] == 8192
    assert resolve_model(config, "decider")["context"] == 8192
    assert resolve_model(config, "eyes")["context"] == 4096

    config["eyes"] = {"runtime": "ollama", "model": "qwen3.5:4b", "adapter": "generic-json"}
    assert resolve_model(config, "eyes")["context"] == 8192
    config["brain"]["context"] = 16384
    assert {resolve_model(config, role)["context"] for role in ("brain", "eyes", "decider")} == {
        16384
    }


@pytest.mark.parametrize(
    ("tag", "installed", "found"),
    [
        ("mertkayacs/deixis-4b:q4_k_m", "deixis-4b", "deixis-4b"),
        ("qwen3.5:2b", "/models/Qwen3.5-2B-Q4_K_M.gguf", "/models/Qwen3.5-2B-Q4_K_M.gguf"),
        ("qwen3.5:2b", "mlx-community/Qwen3.5-2B-4bit", "mlx-community/Qwen3.5-2B-4bit"),
        ("mertkayacs/deem-4b", "mertkayacs/deem-4b:latest", "mertkayacs/deem-4b"),
        ("qwen3.5:2b", "qwen3.5-27b", None),
    ],
)
def test_models_are_found_under_the_names_of_each_runtime(
    tag: str, installed: str, found: str | None
) -> None:
    assert find_model(tag, ["something-else", installed]) == found


def test_a_profile_on_another_runtime_uses_the_models_installed_there() -> None:
    config = profile_config("tiny", "lmstudio", ["deixis-0.8b", "qwen3.5-2b"])

    assert config["brain"]["model"] == "qwen3.5-2b"
    assert config["eyes"]["model"] == "deixis-0.8b"
    assert config["eyes"]["adapter"] == "deixis"
    assert resolve_decider(config)["runtime"] == "lmstudio"


def test_a_server_with_one_model_serves_every_role() -> None:
    config = profile_config("balanced", "llama.cpp", ["/models/Holo-7B-Q4_K_M.gguf"])

    assert config["brain"]["model"] == config["eyes"]["model"] == "/models/Holo-7B-Q4_K_M.gguf"
    assert config["eyes"]["adapter"] == "holo"


def test_hermes_decides_with_a_model_that_can(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        'profile = "hermes"\n[decider]\nruntime = "ollama"\nmodel = "hermes3:8b"\n',
        encoding="utf-8",
    )

    assert resolve_decider(load_config(path))["model"] == "qwen3.5:4b"

    installed = ["hermes-3-llama-3.1-8b", "qwen3.5-4b", "deixis-4b"]
    there = resolve_decider(profile_config("hermes", "lmstudio", installed))
    assert (there["runtime"], there["model"]) == ("lmstudio", "qwen3.5-4b")
    missing = resolve_decider(profile_config("hermes", "lmstudio", ["hermes3-8b", "deixis-4b"]))
    assert missing["model"] == "hermes3-8b"
