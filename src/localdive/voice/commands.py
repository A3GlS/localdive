"""Short phrases with a fixed meaning, in every language of the overlay. Needs no voice package."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator
from difflib import SequenceMatcher
from typing import Literal

# One line per language: en, tr, de, es, fr, it, pt, ar, hi, bn, ja, ko, zh, sw.
STOP_PHRASES = (
    "stop|stop it|stop that|stop now|cancel|cancel that|abort|halt|wait|hold on|enough|never mind",
    "dur|durun|durdur|dursun|iptal|iptal et|bekle|yeter|kes|vazgeç|vazgeçtim|boş ver|boşver",
    "stopp|halt|halt an|anhalten|abbrechen|abbruch|brich ab|warte|warte mal|hör auf|aufhören|"
    "genug|vergiss es",
    "para|parar|pare|alto|detente|detén|detener|cancela|cancelar|espera|basta|déjalo|olvídalo",
    "arrête|arrêter|arrêtez|annule|annuler|annulez|attends|attendez|ça suffit|laisse tomber",
    "ferma|fermati|fermo|annulla|aspetta|basta|smetti|lascia stare|lascia perdere",
    "pare|parar|cancela|cancele|cancelar|espera|espere|chega|deixa pra lá|deixa para lá",
    "توقف|توقفي|قف|أوقف|وقف|إلغاء|ألغ|الغي|انتظر|كفى|خلاص",
    "रुको|रुकिए|रुक जाओ|रुकें|ठहरो|रद्द|रद्द करो|रद्द करें|बस|बस करो|बंद करो|स्टॉप|कैंसल",
    "থামো|থামুন|থাম|দাঁড়াও|বাতিল|বাতিল করো|বাতিল করুন|বন্ধ করো|অপেক্ষা করো|স্টপ",
    "止まって|止めて|とまって|とめて|やめて|待って|まって|ちょっと待って|ストップ|キャンセル|中止|停止",
    "멈춰|멈춰요|멈춰줘|멈춰 줘|그만|그만해|취소|취소해|취소해줘|잠깐|잠깐만|기다려|정지|중지|스톱",
    "停|停止|停下|停下来|取消|等等|等一下|暂停|算了|住手|别动",
    "simama|acha|sitisha|ghairi|subiri|ngoja|komesha|inatosha",
)
CLEAR_PHRASES = (
    "clear|clear it|clear all|clear the screen|clear the drawings|clear the screen drawings|"
    "remove the drawings|hide the drawings|erase the drawings",
    "temizle|ekranı temizle|çizimleri temizle|çizimleri sil|çizimleri kaldır|işaretleri kaldır",
    "leeren|aufräumen|zeichnungen löschen|lösche die zeichnungen|zeichnungen entfernen|"
    "entferne die zeichnungen|markierungen entfernen|markierungen löschen",
    "limpiar|limpia|limpia la pantalla|borra los dibujos|quita los dibujos|borra las marcas",
    "efface|effacer|efface l'écran|efface les dessins|enlève les dessins|supprime les dessins",
    "pulisci|pulisci lo schermo|cancella i disegni|togli i disegni|rimuovi i disegni",
    "limpar|limpe|limpa|limpar a tela|limpe a tela|apague os desenhos|remova os desenhos",
    "امسح|امسح الشاشة|امسح الرسومات|أزل الرسومات",
    "साफ़ करो|साफ करो|स्क्रीन साफ़ करो|स्क्रीन साफ करो|चित्र हटाओ|निशान हटाओ",
    "পরিষ্কার করো|স্ক্রিন পরিষ্কার করো|আঁকা মুছে ফেলো|দাগ মুছে ফেলো",
    "クリア|画面をクリア|画面をクリアして|描画を消して|図を消して|マークを消して",
    "클리어|화면 지워|화면 지워줘|화면 정리해|그림 지워|그림 지워줘|표시 지워|표시 지워줘",
    "清除|清屏|清除屏幕|清除标记|清除图形|清空标记",
    "safisha|safisha skrini|futa michoro|ondoa michoro",
)
NEW_PHRASES = (
    "start over|new conversation|start a new conversation|clear the conversation|"
    "reset the conversation|forget everything",
    "baştan başla|en baştan başla|sıfırdan başla|yeni konuşma|yeni sohbet|konuşmayı sıfırla|"
    "her şeyi unut",
    "von vorn|von vorne|fang von vorne an|neu anfangen|neues gespräch|neue unterhaltung|"
    "vergiss alles",
    "empezar de nuevo|empieza de nuevo|empecemos de nuevo|nueva conversación|olvida todo",
    "recommence|recommencer|recommençons|nouvelle conversation|oublie tout",
    "ricomincia|ricominciamo|ricomincia da capo|nuova conversazione|dimentica tutto",
    "começar de novo|comece de novo|recomeçar|nova conversa|esqueça tudo",
    "ابدأ من جديد|محادثة جديدة|انس كل شيء",
    "फिर से शुरू करो|नए सिरे से शुरू करो|नई बातचीत",
    "আবার শুরু করো|নতুন করে শুরু করো|নতুন কথোপকথন",
    "最初から|最初からやり直して|新しい会話",
    "처음부터|처음부터 다시|처음부터 다시 시작해|새 대화|새로운 대화",
    "重新开始|新对话|新的对话|开始新对话",
    "anza upya|mazungumzo mapya",
)
YES_PHRASES = (
    "yes|yeah|yep|sure|ok|okay|allow|allow it|confirm|go ahead|do it|yes do it",
    "evet|tamam|olur|peki|onayla|onaylıyorum|izin ver|yap|devam et",
    "ja|jawohl|klar|gerne|okay|erlauben|bestätigen|mach das|mach es|ja bitte",
    "sí|vale|claro|adelante|hazlo|permitir|de acuerdo",
    "oui|ouais|d'accord|vas-y|autoriser|bien sûr",
    "sì|va bene|certo|procedi|consenti|d'accordo",
    "sim|claro|pode|pode sim|permitir|isso",
    "نعم|أجل|حسنا|موافق|أيوه|اسمح",
    "हाँ|हां|जी|जी हाँ|जी हां|ठीक है|कर दो",
    "হ্যাঁ|হাঁ|জি|ঠিক আছে|করো",
    "はい|うん|ええ|いいよ|いいです|オーケー|お願いします|許可",
    "네|예|응|그래|좋아|허용|해줘",
    "是|是的|对|好|好的|可以|行|允许|确定",
    "ndiyo|sawa|haya|ruhusu",
)
NO_PHRASES = (
    "no|nope|no thanks|don't|do not|don't do it|deny|not now",
    "hayır|yok|olmaz|istemiyorum|yapma|izin verme|reddet|şimdi değil",
    "nein|nee|nein danke|lieber nicht|ablehnen|nicht jetzt",
    "no|mejor no|no gracias|denegar|ahora no",
    "non|non merci|refuser|pas maintenant",
    "no|no grazie|nega|non ora",
    "não|negar|agora não|não obrigado",
    "لا|كلا|ليس الآن|ارفض",
    "नहीं|ना|मत करो|अभी नहीं",
    "না|এখন না",
    "いいえ|いや|だめ|ダメ|いらない|拒否",
    "아니|아니요|아니오|안 돼|안돼|거부|싫어",
    "不|不要|不用|不行|不可以|不是|拒绝",
    "hapana|la|si sasa",
)
NEXT_PHRASES = (
    "then|and|and then|also|next|after that|afterwards",
    "sonra|ve|ayrıca|bir de|ardından|ondan sonra|daha sonra",
    "dann|und|und dann|danach|anschließend|außerdem|als nächstes",
    "luego|después|y|y luego|también|además",
    "ensuite|puis|et|et puis|aussi|après",
    "poi|e|e poi|anche|dopo|inoltre",
    "depois|e|e depois|também|em seguida",
    "ثم|وبعد ذلك|بعد ذلك|أيضا|بعدها",
    "फिर|और|और फिर|उसके बाद|इसके बाद",
    "তারপর|এরপর|এবং|আর",
    "それから|次に|そして|その後",
    "그리고|그다음|그 다음|그다음에|그 다음에|또|이어서",
    "然后|接着|还有|另外|之后",
    "kisha|halafu|na|pia|baadaye",
)
# Said around the phrase without changing its meaning.
POLITE = (
    "please|hey|localdive|local dive|lütfen|bitte|por favor|s'il te plaît|s'il vous plaît|"
    "per favore|من فضلك|कृपया|দয়া করে|ください|주세요|제발|请|tafadhali"
)
BEFORE_STOP = "no|ok|okay|oh|hayır|tamam|nein|non|não|لا|नहीं|না|いや|아니|不"
ECHO_SHARE = 0.6
"""Share of matching words that makes the start of a transcript localdive's own voice."""


def _tokens(text: str) -> Iterator[tuple[str, int, int]]:
    """Words with their place in the text. Characters stand alone where a script has no spaces."""
    word, start = "", 0
    for index, char in enumerate(text + " "):
        alone = _has_no_spaces(char)
        if word and (alone or unicodedata.category(char)[0] not in "LNM"):
            yield _plain(word), start, index
            word = ""
        if alone:
            yield _plain(char), index, index + 1
        elif unicodedata.category(char)[0] in "LNM":
            start = index if not word else start
            word += char
    # The space added above closes the last word.


def _has_no_spaces(char: str) -> bool:
    code = ord(char)
    return 0x3040 <= code <= 0x30FF or 0x3400 <= code <= 0x9FFF or 0xF900 <= code <= 0xFAFF


def _plain(word: str) -> str:
    """Lower case without Latin accents, so that İ, I, é and e compare equal."""
    parts = unicodedata.normalize("NFKD", word.casefold().replace("ı", "i"))
    return unicodedata.normalize("NFC", "".join(c for c in parts if not 0x300 <= ord(c) <= 0x36F))


def _words(text: str) -> tuple[str, ...]:
    return tuple(word for word, _, _ in _tokens(text))


def _phrases(*lines: str) -> frozenset[tuple[str, ...]]:
    return frozenset(_words(phrase) for line in lines for phrase in line.split("|"))


_STOP = _phrases(*STOP_PHRASES)
_CLEAR = _phrases(*CLEAR_PHRASES)
_NEW = _phrases(*NEW_PHRASES)
_YES = _phrases(*YES_PHRASES)
_NO = _phrases(*NO_PHRASES)
_NEXT = _phrases(*NEXT_PHRASES)
_POLITE = _phrases(POLITE)
_BEFORE_STOP = _phrases(BEFORE_STOP)
_LONGEST = max(map(len, _STOP | _CLEAR | _NEW | _YES | _NO | _NEXT | _POLITE))


def _only(
    words: tuple[str, ...],
    phrases: frozenset[tuple[str, ...]],
    fillers: frozenset[tuple[str, ...]] = _POLITE,
) -> bool:
    """True when the words are phrases of one kind, with nothing but fillers around them."""
    found = False
    while words:
        for size in range(min(_LONGEST, len(words)), 0, -1):
            if words[:size] in phrases:
                found, words = True, words[size:]
                break
            if words[:size] in fillers:
                words = words[size:]
                break
        else:
            return False
    return found


def fixed_request(text: str) -> Literal["stop", "clear", "new"] | None:
    """What a whole request means when no model is needed to understand it.

    stop ends what runs, clear removes the drawings, new empties the conversation.
    """
    words = _words(text)
    if _only(words, _STOP, _POLITE | _BEFORE_STOP):
        return "stop"
    if _only(words, _CLEAR):
        return "clear"
    return "new" if _only(words, _NEW) else None


def yes_or_no(text: str) -> bool | None:
    """The answer to a question, or None when the text is something else."""
    words = _words(text)
    if _only(words, _NO):
        return False
    return True if _only(words, _YES) else None


def is_follow_up(text: str) -> bool:
    """True when a request is meant to run after the current one ("then open the mail")."""
    words = _words(text)
    return any(words[:size] in _NEXT for size in range(1, min(_LONGEST, len(words) - 1) + 1))


def without_echo(heard: str, spoken: str) -> str:
    """What the user said in a transcript that may start with localdive's own voice."""
    tokens = list(_tokens(heard))
    words = [word for word, _, _ in tokens]
    matcher = SequenceMatcher(None, _words(spoken), words, autojunk=False)
    matched = end = 0
    for _, start, size in matcher.get_matching_blocks():
        matched += size
        if size and matched >= ECHO_SHARE * (start + size):
            end = start + size
    if end == len(tokens):
        return ""
    return heard[tokens[end][1] :].strip() if end else heard.strip()
