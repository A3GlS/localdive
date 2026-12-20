import sys
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QMessageBox

from localdive import config
from localdive.overlay.model_settings import ModelCheckDialog, ModelSettingsDialog
from localdive.providers.detect import RuntimeInfo


def test_model_settings_saves_selected_game_model_and_adapter(qapp, monkeypatch, tmp_path) -> None:
    saved: list[dict] = []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: QMessageBox.StandardButton.Ok)
    dialog = ModelSettingsDialog(
        "en",
        config=config.profile_config("balanced"),
        runtimes=[
            RuntimeInfo(
                "ollama",
                "http://127.0.0.1:11434/v1",
                ["qwen3.5:4b", "mertkayacs/deixis-4b-games"],
            )
        ],
        saver=lambda value: (saved.append(value) or tmp_path / "config.toml"),
    )

    dialog.models["eyes"].setCurrentText("mertkayacs/deixis-4b-games")
    dialog._save()

    assert dialog.runtime_labels["eyes"].text() == "ollama"
    assert dialog.result() == dialog.DialogCode.Accepted
    assert dialog.saved_path == Path(tmp_path / "config.toml")
    assert saved[0]["eyes"]["model"] == "mertkayacs/deixis-4b-games"
    assert saved[0]["eyes"]["adapter"] == "deixis"
    assert saved[0]["profile"] == "balanced"


def test_profile_change_uses_profile_models_and_preserves_user_settings(
    qapp, monkeypatch, tmp_path
) -> None:
    saved: list[dict] = []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: QMessageBox.StandardButton.Ok)
    current = config.profile_config("balanced")
    current["language"] = "de"
    current["brain"]["base_url"] = "http://127.0.0.1:1234/v1"
    current["brain"]["api_key_env"] = "LOCALDIVE_TEST_KEY"
    dialog = ModelSettingsDialog(
        "de",
        config=current,
        runtimes=[RuntimeInfo("ollama", "http://127.0.0.1:11434/v1", ["qwen3.5:2b"])],
        saver=lambda value: (saved.append(value) or tmp_path / "config.toml"),
    )

    dialog.profile.setCurrentIndex(dialog.profile.findData("tiny"))
    assert dialog.models["brain"].currentText() == "qwen3.5:2b"
    dialog._save()

    assert saved[0]["profile"] == "tiny"
    assert saved[0]["language"] == "de"
    assert saved[0]["brain"]["base_url"] == "http://127.0.0.1:1234/v1"
    assert saved[0]["brain"]["api_key_env"] == "LOCALDIVE_TEST_KEY"


def test_profile_change_applies_new_defaults_but_keeps_custom_values(
    qapp, monkeypatch, tmp_path
) -> None:
    saved: list[dict] = []
    monkeypatch.setattr(QMessageBox, "information", lambda *args: QMessageBox.StandardButton.Ok)
    current = config.profile_config("balanced")
    current["brain"]["base_url"] = "http://127.0.0.1:1234/v1"
    dialog = ModelSettingsDialog(
        "en",
        config=current,
        runtimes=[
            RuntimeInfo(
                "ollama",
                "http://127.0.0.1:11434/v1",
                ["hermes3:8b", "mertkayacs/deixis-4b:q4_k_m"],
            )
        ],
        saver=lambda value: (saved.append(value) or tmp_path / "config.toml"),
    )

    dialog.profile.setCurrentIndex(dialog.profile.findData("hermes"))
    dialog._save()

    assert saved[0]["brain"]["model"] == "hermes3:8b"
    assert saved[0]["brain"]["vision"] is False
    assert saved[0]["brain"]["base_url"] == "http://127.0.0.1:1234/v1"


def test_save_and_check_persists_settings_and_requests_model_check(qapp, tmp_path) -> None:
    saved: list[dict] = []
    dialog = ModelSettingsDialog(
        "en",
        config=config.profile_config("tiny"),
        runtimes=[
            RuntimeInfo("ollama", "http://127.0.0.1:11434/v1", ["lfm3:1.7b"])
        ],
        saver=lambda value: (saved.append(value) or tmp_path / "config.toml"),
    )

    dialog.models["brain"].setCurrentText("lfm3:1.7b")
    dialog._save_and_check()

    assert dialog.result() == dialog.DialogCode.Accepted
    assert dialog.quick_check_requested is True
    assert saved[0]["brain"]["model"] == "lfm3:1.7b"
    assert dialog.saved_path == tmp_path / "config.toml"


def test_model_check_launches_the_non_desktop_doctor_command(qapp, monkeypatch) -> None:
    started: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(
        QProcess,
        "start",
        lambda _process, program, arguments: started.append((program, arguments)),
    )

    dialog = ModelCheckDialog("en")

    assert started == [
        (sys.executable, ["-m", "localdive", "doctor", "--models-only"])
    ]
    assert dialog.windowTitle() == "Quick model check"
    dialog.close()
