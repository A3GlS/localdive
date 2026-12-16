from localdive.overlay import strings


def test_every_overlay_locale_has_a_mic_label_and_english_stays_mic() -> None:
    assert strings.MIC_LABELS["en"] == "Mic"
    assert all(label.strip() for label in strings.MIC_LABELS.values())
    assert len(strings.MIC_LABELS) == 14


def test_mic_label_matches_the_locale_then_its_language_then_english() -> None:
    assert strings.mic_label("pt-BR") == "Microfone"
    assert strings.mic_label("de_AT") == "Mikrofon"
    assert strings.mic_label("pt") == "Mic"
