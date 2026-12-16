"""Overlay strings that ship in more than one language, keyed by locale code."""

from __future__ import annotations

DEFAULT_LOCALE = "en"

MIC_LABELS = {
    "en": "Mic",
    "tr": "Mikrofon",
    "de": "Mikrofon",
    "es": "Micrófono",
    "it": "Microfono",
    "fr": "Micro",
    "pt-BR": "Microfone",
    "ja": "マイク",
    "ko": "마이크",
    "zh-CN": "麦克风",
    "ar": "الميكروفون",
    "hi": "माइक",
    "bn": "माइक",
    "sw": "Maikrofoni",
}


def mic_label(locale: str) -> str:
    """The mic chip label for a locale code such as "tr", "pt-BR" or "de_DE".

    A code without an entry falls back to its language, then to English.
    """
    code = locale.replace("_", "-")
    if code not in MIC_LABELS:
        code = code.split("-", 1)[0]
    return MIC_LABELS.get(code, MIC_LABELS[DEFAULT_LOCALE])
