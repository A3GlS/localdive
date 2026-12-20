"""Local model selection dialog opened from the system tray."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from copy import deepcopy
from pathlib import Path
from typing import Any

from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from localdive import config as config_module
from localdive.overlay import strings
from localdive.providers.detect import RuntimeInfo, detect_runtimes

_ADAPTERS = ("deixis", "holo", "uitars", "qwen2.5-vl", "os-atlas", "generic-json")
_ROLES = ("brain", "eyes", "decider")


class ModelSettingsDialog(QDialog):
    def __init__(
        self,
        locale: str,
        parent: QWidget | None = None,
        *,
        config: dict[str, Any] | None = None,
        runtimes: Sequence[RuntimeInfo] | None = None,
        saver: Callable[[dict[str, Any]], Path] | None = None,
    ) -> None:
        super().__init__(parent)
        self._locale = strings.resolve_locale(locale)
        self._config = deepcopy(config if config is not None else config_module.load_config())
        self._runtimes = list(runtimes if runtimes is not None else detect_runtimes())
        self._saver = saver or config_module.save_config
        self.saved_path: Path | None = None
        self.quick_check_requested = False
        self.setWindowTitle(strings.text(self._locale, "settings_models"))
        self.setModal(True)

        layout = QVBoxLayout(self)
        self.hint = QLabel(strings.text(self._locale, "settings_hint"), self)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.check_hint = QLabel(strings.text(self._locale, "settings_check_hint"), self)
        self.check_hint.setWordWrap(True)
        layout.addWidget(self.check_hint)

        self.profile = QComboBox(self)
        self._profiles = config_module.available_profiles()
        for name, profile in self._profiles.items():
            self.profile.addItem(name, name)
            self.profile.setItemData(
                self.profile.count() - 1,
                profile.get("description", ""),
                Qt.ItemDataRole.ToolTipRole,
            )
        self.profile.setCurrentIndex(
            max(0, self.profile.findData(str(self._config.get("profile", "balanced"))))
        )
        profile_form = QFormLayout()
        profile_form.addRow(strings.text(self._locale, "settings_profile"), self.profile)
        layout.addLayout(profile_form)

        self.models: dict[str, QComboBox] = {}
        self.runtime_labels: dict[str, QLabel] = {}
        self.adapters: dict[str, QComboBox] = {}
        self.warnings: dict[str, QLabel] = {}
        self.model_runtimes: dict[str, str] = {}
        model_form = QFormLayout()
        for role in _ROLES:
            row = QVBoxLayout()
            model = QComboBox(self)
            model.setEditable(True)
            model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            model.setToolTip(strings.text(self._locale, "settings_not_installed"))
            self.models[role] = model
            runtime_label = QLabel(self)
            self.runtime_labels[role] = runtime_label
            model_row = QHBoxLayout()
            model_row.addWidget(runtime_label)
            model_row.addWidget(model, 1)
            row.addLayout(model_row)

            if role == "eyes":
                adapter = QComboBox(self)
                adapter.addItems(_ADAPTERS)
                self.adapters[role] = adapter
                adapter_form = QFormLayout()
                adapter_form.addRow(strings.text(self._locale, "settings_adapter"), adapter)
                row.addLayout(adapter_form)

            warning = QLabel(self)
            warning.setWordWrap(True)
            warning.setVisible(False)
            self.warnings[role] = warning
            row.addWidget(warning)
            model_form.addRow(strings.text(self._locale, f"settings_{role}"), row)

            model.currentTextChanged.connect(
                lambda _text, selected=role: self._update_warning(selected)
            )
            if role == "eyes":
                model.currentTextChanged.connect(self._match_deixis_adapter)

        layout.addLayout(model_form)
        buttons = QDialogButtonBox(self)
        self.save_button = buttons.addButton(
            strings.text(self._locale, "settings_save"), QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.check_button = buttons.addButton(
            strings.text(self._locale, "settings_check"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self.check_button.setToolTip(strings.text(self._locale, "settings_check_hint"))
        self.cancel_button = buttons.addButton(
            strings.text(self._locale, "settings_cancel"), QDialogButtonBox.ButtonRole.RejectRole
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        self.check_button.clicked.connect(self._save_and_check)
        layout.addWidget(buttons)

        self.profile.currentIndexChanged.connect(self._load_profile)
        self._load_profile()
        self.profile.setCurrentIndex(
            max(0, self.profile.findData(str(self._config.get("profile", "balanced"))))
        )
        self._populate(self._config)

    def _runtime_models(self, runtime: str) -> list[str]:
        return sorted(
            {
                model
                for entry in self._runtimes
                if entry.runtime == runtime
                for model in entry.models
            },
            key=str.casefold,
        )

    def _role_config(self, config: dict[str, Any], role: str) -> dict[str, Any]:
        if role == "decider":
            return config_module.resolve_decider(config)
        value = config.get(role, {})
        return value if isinstance(value, dict) else {}

    def _set_model(self, role: str, config: dict[str, Any]) -> None:
        settings = self._role_config(config, role)
        combo = self.models[role]
        runtime = str(settings.get("runtime", "ollama"))
        self.model_runtimes[role] = runtime
        self.runtime_labels[role].setText(runtime)
        current = str(settings.get("model", ""))
        choices = self._runtime_models(runtime)
        if current and current not in choices:
            choices.insert(0, current)
        combo.clear()
        combo.addItems(choices)
        combo.setCurrentText(current)
        if role == "eyes":
            adapter = str(settings.get("adapter", "generic-json"))
            self.adapters[role].setCurrentText(adapter)
        self._update_warning(role)

    def _populate(self, config: dict[str, Any]) -> None:
        for role in _ROLES:
            self._set_model(role, config)

    def _profile_defaults(self, profile: str) -> dict[str, Any]:
        defaults = config_module.profile_config(profile)
        for role in ("brain", "eyes"):
            runtime = self._role_config(self._config, role).get("runtime")
            if isinstance(runtime, str):
                defaults[role]["runtime"] = runtime
        decider = config_module.resolve_decider(defaults)
        current_runtime = config_module.resolve_decider(self._config).get("runtime")
        if isinstance(current_runtime, str):
            decider["runtime"] = current_runtime
        defaults["decider"] = decider
        return defaults

    def _load_profile(self, *_: object) -> None:
        profile = self.profile.currentData()
        if isinstance(profile, str):
            self._populate(self._profile_defaults(profile))

    def _update_warning(self, role: str) -> None:
        runtime = self.model_runtimes[role]
        installed = self._runtime_models(runtime)
        selected = self.models[role].currentText().strip()
        warning = self.warnings[role]
        missing = bool(installed and selected and selected not in installed)
        warning.setText(strings.text(self._locale, "settings_not_installed"))
        warning.setVisible(missing)

    def _match_deixis_adapter(self, model: str) -> None:
        if "deixis" in model.casefold():
            self.adapters["eyes"].setCurrentText("deixis")

    def _updated_config(self) -> dict[str, Any]:
        config = deepcopy(self._config)
        profile = str(self.profile.currentData() or "balanced")
        defaults = self._profile_defaults(profile)
        previous_defaults = config_module.profile_config(
            str(self._config.get("profile", "balanced"))
        )
        config["profile"] = profile

        for role in ("brain", "eyes"):
            settings = deepcopy(self._role_config(defaults, role))
            previous = self._role_config(previous_defaults, role)
            current = self._role_config(self._config, role)
            for key, value in current.items():
                if key not in previous or value != previous[key]:
                    settings[key] = value
            settings["model"] = self.models[role].currentText().strip()
            if role == "eyes":
                settings["adapter"] = self.adapters[role].currentText()
            config[role] = settings

        decider = config_module.resolve_decider(defaults)
        previous_decider = config_module.resolve_decider(previous_defaults)
        current_decider = config_module.resolve_decider(self._config)
        for key, value in current_decider.items():
            if key not in previous_decider or value != previous_decider[key]:
                decider[key] = value
        decider["model"] = self.models["decider"].currentText().strip()
        baseline_decider = config_module.resolve_decider(defaults)
        if decider == baseline_decider:
            config.pop("decider", None)
        else:
            config["decider"] = decider
        return config

    def _save_config(self) -> bool:
        config = self._updated_config()
        if not all(
            self.models[role].currentText().strip() for role in _ROLES
        ):
            QMessageBox.warning(
                self, self.windowTitle(), strings.text(self._locale, "settings_hint")
            )
            return False
        try:
            self.saved_path = self._saver(config)
        except OSError as error:
            QMessageBox.warning(self, self.windowTitle(), str(error))
            return False
        return True

    def _save(self) -> None:
        if not self._save_config():
            return
        QMessageBox.information(
            self,
            self.windowTitle(),
            f"{strings.text(self._locale, 'settings_saved')}\n{self.saved_path}",
        )
        self.accept()

    def _save_and_check(self) -> None:
        if not self._save_config():
            return
        self.quick_check_requested = True
        self.accept()


class ModelCheckDialog(QDialog):
    """Run the configured model checks without interacting with the desktop."""

    def __init__(self, locale: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._locale = strings.resolve_locale(locale)
        self.setWindowTitle(strings.text(self._locale, "settings_check_title"))
        self.setModal(True)
        self.resize(680, 460)
        self.setMinimumSize(480, 320)

        layout = QVBoxLayout(self)
        self.hint = QLabel(strings.text(self._locale, "settings_check_hint"), self)
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.status = QLabel(strings.text(self._locale, "status_thinking"), self)
        layout.addWidget(self.status)
        self.output = QPlainTextEdit(self)
        self.output.setReadOnly(True)
        self.output.setAccessibleName(strings.text(self._locale, "settings_check_title"))
        layout.addWidget(self.output, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._process = QProcess(self)
        self._process.readyReadStandardOutput.connect(self._append_output)
        self._process.readyReadStandardError.connect(self._append_output)
        self._process.finished.connect(self._finished)
        self._process.errorOccurred.connect(self._process_error)
        self._process.start(
            sys.executable,
            ["-m", "localdive", "doctor", "--models-only"],
        )

    def _append_output(self) -> None:
        for read in (
            self._process.readAllStandardOutput,
            self._process.readAllStandardError,
        ):
            content = bytes(read().data()).decode("utf-8", errors="replace").strip()
            if content:
                self.output.appendPlainText(content)

    def _finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        self._append_output()
        finished = exit_status == QProcess.ExitStatus.NormalExit
        key = "status_ready" if exit_code == 0 and finished else "status_error"
        self.status.setText(strings.text(self._locale, key))

    def _process_error(self, error: QProcess.ProcessError) -> None:
        self.status.setText(strings.text(self._locale, "status_error"))
        if error == QProcess.ProcessError.FailedToStart:
            self.output.appendPlainText(self._process.errorString())
