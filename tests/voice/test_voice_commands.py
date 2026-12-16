from __future__ import annotations

import pytest

from localdive.voice.commands import fixed_request, is_follow_up, without_echo, yes_or_no


@pytest.mark.parametrize(
    "text",
    [
        "stop",
        "Stop.",
        "stop stop",
        "Please stop!",
        "No, stop it.",
        "Hold on",
        "Dur!",
        "İPTAL ET",
        "Tamam, dur.",
        "Vazgeç",
        "Stopp, bitte.",
        "Hör auf!",
        "Nein, warte mal",
        "Detente, por favor",
        "Arrête !",
        "ARRETE",
        "Fermati",
        "Cancela",
        "توقف",
        "إلغاء",
        "रुको",
        "बंद करो।",
        "থামো",
        "止まって",
        "ストップ。",
        "止めてください",
        "멈춰",
        "그만해 주세요",
        "停下来",
        "等一下。",
        "Simama",
    ],
)
def test_stop_is_understood_in_every_language(text: str) -> None:
    assert fixed_request(text) == "stop"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "no",
        "please",
        "stop the music",
        "press the stop button",
        "wait 3 seconds",
        "durum çubuğunu aç",
        "Warteschlange öffnen",
        "para la música",
        "停止音乐播放",
        "止まっている動画を再生して",
    ],
)
def test_requests_that_contain_a_stop_word_are_not_a_stop(text: str) -> None:
    assert fixed_request(text) is None


@pytest.mark.parametrize(
    ("text", "meaning"),
    [
        ("clear", "clear"),
        ("Clear the screen drawings, please.", "clear"),
        ("Ekranı temizle", "clear"),
        ("ÇİZİMLERİ KALDIR", "clear"),
        ("Zeichnungen löschen", "clear"),
        ("Efface les dessins", "clear"),
        ("Limpia la pantalla", "clear"),
        ("Pulisci lo schermo", "clear"),
        ("Limpe a tela", "clear"),
        ("امسح الشاشة", "clear"),
        ("स्क्रीन साफ़ करो", "clear"),
        ("স্ক্রিন পরিষ্কার করো", "clear"),
        ("画面をクリアしてください", "clear"),
        ("화면 지워 주세요", "clear"),
        ("清除标记", "clear"),
        ("Safisha skrini", "clear"),
        ("Start over.", "new"),
        ("New conversation", "new"),
        ("Baştan başla", "new"),
        ("Neues Gespräch, bitte", "new"),
        ("Nueva conversación", "new"),
        ("Recommençons", "new"),
        ("Nuova conversazione", "new"),
        ("Nova conversa", "new"),
        ("محادثة جديدة", "new"),
        ("नई बातचीत", "new"),
        ("নতুন কথোপকথন", "new"),
        ("新しい会話", "new"),
        ("새 대화", "new"),
        ("重新开始", "new"),
        ("Anza upya", "new"),
        ("clear the cache", None),
        ("clear the search field", None),
        ("delete the drawing on page 3", None),
        ("start over the video", None),
        ("Yeni sohbet penceresini aç", None),
    ],
)
def test_clear_and_start_over_need_no_model(text: str, meaning: str | None) -> None:
    assert fixed_request(text) == meaning


@pytest.mark.parametrize(
    ("text", "answer"),
    [
        ("Yes", True),
        ("okay", True),
        ("Yes, please.", True),
        ("Evet", True),
        ("Tamam", True),
        ("Ja, bitte!", True),
        ("Sí", True),
        ("नहीं", False),
        ("हाँ", True),
        ("はい", True),
        ("아니요", False),
        ("不要", False),
        ("好的", True),
        ("No", False),
        ("no no", False),
        ("Hayır", False),
        ("Nein danke", False),
        ("no, yes", None),
        ("yes or no", None),
        ("yes open the mail", None),
        ("maybe", None),
        ("", None),
    ],
)
def test_answers_to_a_question(text: str, answer: bool | None) -> None:
    assert yes_or_no(text) is answer


@pytest.mark.parametrize(
    ("text", "later"),
    [
        ("then open the mail", True),
        ("And make it bold", True),
        ("After that close the window", True),
        ("Sonra kapat", True),
        ("Ayrıca postayı aç", True),
        ("Danach schließ das Fenster", True),
        ("Als nächstes öffne die Mail", True),
        ("然后打开邮件", True),
        ("次に閉じて", True),
        ("그리고 창을 닫아", True),
        ("then", False),
        ("no, the other one", False),
        ("open the calculator", False),
        ("android settings", False),
        ("", False),
    ],
)
def test_requests_for_later_are_told_apart_from_corrections(text: str, later: bool) -> None:
    assert is_follow_up(text) is later


@pytest.mark.parametrize(
    ("heard", "spoken", "left"),
    [
        ("I opened the settings window", "I opened the settings window.", ""),
        ("opened the setting window", "I opened the settings window.", ""),
        ("opened the settings window stop", "I opened the settings window.", "stop"),
        (
            "I opened the settings window. Now click Back",
            "I opened the settings window.",
            "Now click Back",
        ),
        ("click the back button", "I opened the settings window.", "click the back button"),
        ("Stop!", "Click the blue button.", "Stop!"),
        ("Ayarlar penceresi açıldı dur", "Ayarlar penceresi açıldı.", "dur"),
        ("設定を開きました止まって", "設定を開きました。", "止まって"),
        ("", "anything", ""),
        ("hello", "", "hello"),
    ],
)
def test_own_voice_is_removed_from_a_transcript(heard: str, spoken: str, left: str) -> None:
    assert without_echo(heard, spoken) == left
