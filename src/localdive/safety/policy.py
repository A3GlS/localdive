"""Which actions need a yes from the user, and which ones localdive leaves to the user.

What counts is the control that gets pressed, not the title of the window or the text to type:
"Back" in a window called "Order status" is harmless, and so is the todo "buy milk".
"""

import re
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlsplit

from localdive.agent.targets import fold
from localdive.perception.windows import Window

Deed = Literal["press", "type", "keys", "open", "close"]

_DELETE = "This can delete something for good."
_SEND = "This sends something to other people."
_PAY = "This can cost money."
_INSTALL = "This installs or removes software."
_QUIT = "This can close programs with unsaved work."
_UNSAVED = "This can close work that is not saved."
_UNIDENTIFIED = "This clicks a place localdive could not identify."

# What a button says that does it. Latin words stand without accents and match as whole words.
# English, German, Spanish, French, Italian, Portuguese, Turkish, Swahili, then other scripts.
_VERBS = {
    _DELETE: r"""
        delete|remove|erase|wipe|discard|empty (?:the )?(?:trash|bin|recycle bin)
        |move to (?:the )?(?:trash|bin|recycle bin)|(?:don'?t|without|do not) sav(?:e|ing)
        |clear (?:all|history|data|browsing data|everything)|factory reset
        |format (?:disk|drive|volume|partition)
        |loschen|entfernen|verwerfen|papierkorb leeren|nicht speichern|ohne (?:zu )?speichern
        |in den papierkorb(?: verschieben)?
        |eliminar|borrar|suprimir|descartar|vaciar (?:la )?papelera|no guardar|sin guardar
        |supprimer|effacer|vider la corbeille|ne pas enregistrer|sans enregistrer|retirer
        |elimina(?:re)?|cancella(?:re)?|rimuov(?:i|ere)|scarta(?:re)?|svuota(?: il)? cestino
        |non salvare|senza salvare
        |excluir|apagar|remover|esvaziar (?:a )?lixeira
        |nao (?:salvar|guardar)|sem (?:salvar|guardar)
        |sil|kaldir|cop(?: kutusunu)? bosalt|(?:cop kutusunu|geri donusum kutusunu) bosalt
        |cop(?: kutusuna|e) tasi|kaydetme|kaydetmeden(?: kapat)?|degisiklikleri at
        |futa|ondoa|usihifadhi
        """,
    _SEND: r"""
        send|submit|publish|tweet|^post(?: (?:now|comment|reply|message|update|tweet|this|it))?$
        |senden|absenden|abschicken|verschicken|posten|veroffentlichen|ubermitteln
        |enviar|publicar|postear|postar|envoyer|publier|poster|soumettre
        |invia(?:re)?|pubblica(?:re)?|gonder|yayinla|tuma|chapisha|wasilisha
        """,
    _PAY: r"""
        pay|buy|purchase|donate|transfer|check ?out|place (?:your |the |my )?order|order now
        |(?:complete|confirm|submit) (?:your |the |my )?(?:order|purchase|payment)|book now
        |(?:be)?zahlen|kaufen|bestellen|uberweisen|spenden|jetzt buchen
        |pagar|comprar|(?:realizar|hacer|confirmar|finalizar|fazer) (?:el |o )?(?:pedido|compra)
        |transferir|donar|doar
        |payer|acheter|(?:passer|valider|confirmer) (?:la |ma )?commande
        |paga(?:re)?|acquista(?:re)?|compra(?:re)?|(?:effettua|conferma|invia)(?: l')? ?ordine
        |ode|satin al|siparis(?:i)? (?:ver|onayla|tamamla)|odeme(?:yi)? (?:yap|onayla|tamamla)
        |lipa|nunua|agiza sasa
        """,
    _INSTALL: r"""
        (?:un)?install|(?:de)?installieren|(?:des)?instalar|(?:des)?installer
        |(?:dis)?installa(?:re)?|kur|^yukle$|sakinisha|sanidua
        """,
    _QUIT: r"""
        shut ?down|restart(?: now| (?:the )?computer)?$|reboot|log off
        |herunterfahren|neu ?starten|apagar el equipo|reiniciar|eteindre|redemarrer
        |arresta(?: il sistema)?|riavvia|desligar|bilgisayari kapat|yeniden baslat
        """,
    _UNSAVED: r"""
        close[ -]?button|(?:window|tab) close
        |close (?:(?:the|this|current|all|other) )*(?:windows?|tabs?|documents?|programs?|apps?)
        |close (?:(?:the|this|current|all|other) )*applications?
        |(?:fenster|tab|dokument|programm|anwendung) schlie(?:ss|ß)en
        |schlie(?:ss|ß)(?:en)?[- ]?(?:schaltflache|knopf|taste|button)
        |cerrar (?:(?:la|el|esta|este|todas las|otras) )*(?:ventanas?|pestanas?|documentos?)
        |cerrar (?:(?:los|otros) )*(?:programas?|aplicaciones)|boton (?:de )?cerrar
        |fermer (?:(?:la|le|l'|cette|cet|tous les|toutes les|d'autres) )*(?:fenetres?|onglets?)
        |fermer (?:(?:le|l'|ce|les|d'autres) )*(?:documents?|programmes?|applications?)
        |bouton (?:de )?fermeture|bouton fermer
        |chiud(?:i|ere) (?:(?:la|il|l'|questa|questo|tutte le|altre) )*(?:finestr[ae]|sched[ae])
        |chiud(?:i|ere) (?:(?:il|i|questo|altri) )*(?:document[oi]|programmi|applicazioni)
        |pulsante (?:di )?chiusura|pulsante chiudi|bottone chiudi
        |fechar (?:(?:a|o|esta|este|todas as|outras) )*(?:janelas?|abas?|guias?|documentos?)
        |fechar (?:(?:o|os|outros) )*(?:programas?|aplicacoes)|botao (?:de )?fechar
        |(?:bu |tum |diger )*(?:pencereyi|pencereleri|sekmeyi|sekmeleri|belgeyi) kapat
        |(?:bu |tum |diger )*(?:uygulamayi|programi) kapat|kapat(?:ma)? (?:dugmesi|butonu|tusu)
        |funga (?:dirisha|kichupo|hati|programu)|kitufe cha kufunga
        """,
}
_OTHER_SCRIPTS = {
    _DELETE: (
        "حذف|احذف|إزالة|امسح|إفراغ سلة|عدم الحفظ|हटा|मिटा|डिलीट|ट्रैश खाली|মুছ|সরান|ডিলিট"
        "|削除(?!済|した|され)|消去|破棄|ゴミ箱を空|保存しない"
        "|삭제(?!된)|제거(?!된)|지우기|휴지통 비우기|저장 안"
        "|(?<!已)(?:删除|刪除)|移除|清空|抹掉|丢弃|捨棄|不保存|不儲存"
    ),
    _SEND: (
        "إرسال|أرسل|نشر|انشر|भेज|पोस्ट कर|प्रकाशित कर|सबमिट|পাঠান|পোস্ট কর|প্রকাশ কর|জমা দিন"
        "|送信(?!済|元|者|箱|履歴)|投稿(?:する)?$|公開する|보내기|전송|게시(?!판|물|글)|발행|제출"
        "|(?<!已)(?:发送|發送|傳送)|发布|發佈|发表|發表|提交"
    ),
    _PAY: (
        "ادفع|دفع|شراء|اشتر|تأكيد الطلب|إتمام الطلب|تحويل الأموال|भुगतान|खरीद|ख़रीद|ऑर्डर कर"
        "|পেমেন্ট|পরিশোধ|কিনুন|অর্ডার কর"
        "|購入(?!履歴|済)|支払[うい]|注文(?:する|を?確定)|振込|送金"
        "|결제|구매(?! ?내역)|주문하기|송금|이체"
        "|支付|付款|购买|購買|下单|下單|转账|轉帳|汇款|匯款"
    ),
    _INSTALL: "تثبيت|इंस्टॉल|ইনস্টল|インストール|설치|(?<!已)(?:安装|安裝)|卸载|卸載",
    _QUIT: (
        "إيقاف التشغيل|إعادة التشغيل|शट डाउन|रीस्टार्ट|শাট ডাউন|রিস্টার্ট|シャットダウン|再起動"
        "|시스템 종료|다시 시작|关机|關機|重启|重新啟動"
    ),
    _UNSAVED: (
        "إغلاق (?:النافذة|علامة التبويب|التطبيق|البرنامج|المستند)|زر الإغلاق"
        "|(?:विंडो|टैब|दस्तावेज़|ऐप) बंद करें|बंद करें बटन"
        "|(?:উইন্ডো|ট্যাব|ডকুমেন্ট|অ্যাপ) বন্ধ করুন|বন্ধ বোতাম"
        "|(?:ウィンドウ|タブ|ドキュメント|アプリ)を閉じる|閉じるボタン"
        "|(?:창|탭|문서|앱) 닫기|닫기 버튼"
        "|(?:关闭|關閉)(?:窗口|視窗|标签页|標籤頁|分頁|文档|文件|应用|應用|程序|程式|按钮|按鈕)"
    ),
}
_RISKS = [
    (reason, re.compile(rf"(?<![\w'])(?:{latin})(?![\w'])|{_OTHER_SCRIPTS[reason]}"))
    for reason, words in _VERBS.items()
    for latin in [re.sub(r"\s*\n\s*", "", words)]
]
#: Pressing one of these chooses something. Only buttons, links and menus do what they say.
_CHOICES = {
    "checkbox", "radio", "switch", "tab", "textbox", "combobox", "slider", "listitem", "treeitem"
}  # fmt: skip
_LINK_WORDS = 4  # a longer link is a headline, "How to delete your account"
#: A coordinate pair like "200,150" is where a click was aimed at, not a control localdive found.
_COORD = re.compile(r"-?\d+(?:[.,]\d+)?, ?-?\d+(?:[.,]\d+)?$")

_SECRET = re.compile(
    r"(?<!\w)(?:pass ?(?:word|code|phrase)|pin(?: code)?|cvv|cvc|card number|security code"
    r"|(?:social security|iban|account) number|iban|passwor[dt]|kennwort|kartennummer"
    r"|contrasena|clave|numero de tarjeta|mot de passe|numero de carte|parola|numero di carta"
    r"|senha|palavra-passe|numero do cartao|sifre|kart numarasi|nenosiri)(?!\w)"
    r"|كلمة المرور|पासवर्ड|পাসওয়ার্ড|パスワード|暗証番号|비밀번호|암호|密码|密碼"
)
_COMMANDS = re.compile(
    r"(?:^|\s)(?:sudo|rm\s+(?:-[a-z]*r|--recursive)|mkfs|shutdown|reboot"
    r"|rmdir\s+/[a-z]*s|rd\s+/[a-z]*s|del\s+/[a-z]*[fsq]"
    r"|remove-item\b[^\n\r]*-recurse\b|dd\s+if=\S+"
    r"|powershell(?:\.exe)?\s+[^\n\r]*-(?:enc(?:odedcommand)?|e|c|command)\b)(?:\s|$)"
    r"|\|\s*(?:ba|z|da)?sh(?:\s|$)",
    re.I,
)
_PROGRAM = re.compile(r"\.(?:exe|msi|msix|bat|cmd|ps1|deb|rpm|run|appimage|dmg|pkg|sh)$", re.I)
_LOCAL_EXEC = re.compile(
    r"\.(?:vbs|vbe|js|jse|wsf|wsh|hta|scr|pif|reg|msc|cpl|lnk|inf|jar"
    r"|command|workflow|scpt|applescript|desktop)$",
    re.I,
)
_JS_APP_NAMES = re.compile(
    r"^(?:node|next|nuxt|vue|react|three|express|nest|electron|alpine|htmx)\.js$",
    re.I,
)
_URI_SCHEME = re.compile(r"^([a-z][a-z0-9+.-]+):", re.I)
_DANGEROUS_SCHEMES = frozenset(
    {
        "file",
        "javascript",
        "vbscript",
        "data",
        "ms-appinstaller",
        "ms-msdt",
        "search-ms",
        "shell",
        "hcp",
        "mhtml",
    }
)

_TERMINALS = re.compile(
    r"(?<!\w)(?:(?:[\w-]*[\s.-])?terminal|iterm2?|konsole|xterm|uxterm|urxvt|alacritty|kitty|wezterm"
    r"|ghostty|tilix|terminator|powershell|command prompt|windows command processor|cmd)(?!\w)"
)
_MESSENGERS = re.compile(
    r"(?<!\w)(?:g?mail|outlook|thunderbird|proton mail|spark|slack|discord|teams|telegram|whatsapp"
    r"|signal|messages|messenger|skype|element|wechat|line|viber|zoom)(?!\w)"
)
# Dialogs of the system that ask for a permission, a password or an installation.
_SYSTEM_APPS = re.compile(
    r"^(?:usernotificationcenter|securityagent|universalaccessauthwarn|coreservicesuiagent"
    r"|loginwindow|installer|consent.*|credential.*|windows.? installer|msiexec.*|setup/uninstall"
    r"|.*polkit.*|.*policykit.*|lxpolkit|pinentry.*|gcr-prompter|gksu.*|kdesu.*|.*askpass)$"
)
_SYSTEM_TITLES = re.compile(
    # User Account Control and Windows Security. The incoming title is folded.
    r"^(?:user account control|benutzerkontensteuerung|control de cuentas de usuario"
    r"|controle de compte d['’]utilisateur|controllo dell['’]account utente"
    r"|controle de conta de usuario|kullanici hesabi denetimi|udhibiti wa akaunti ya mtumiaji"
    r"|التحكم في حساب المستخدم|उपयोगकर्ता खाता नियंत्रण|ব্যবহারকারীর অ্যাকাউন্ট নিয়ন্ত্রণ"
    r"|ユーザー アカウント制御|사용자 계정 컨트롤|用户帐户控制"
    r"|windows security|windows-sicherheit|seguridad de windows|securite windows"
    r"|sicurezza di windows|seguranca do windows|windows guvenligi|usalama wa windows"
    r"|أمن windows|أمان windows|windows सुरक्षा|windows নিরাপত্তা"
    r"|windows セキュリティ|windows 보안|windows 安全中心"
    # GNOME Shell and KDE's polkit agent sometimes translate the same prompt differently.
    r"|authenticat(?:e|ion required)|authentifizierung.*|anmeldung erforderlich"
    r"|se necesita autenticacion|authentification (?:necessaire|requise)"
    r"|richiesta autenticazione|autenticazione richiesta|autenticacao necessaria"
    r"|kimlik dogrulama.*|uthibitishaji unahitajika|الاستيثاق مطلوب"
    r"|सत्यापन आवश्यक|प्रमाणित करना|প্রমাণীকরণ আবশ্যক"
    r"|認証が必要です|인증이 필요합니다|인증 필요함|需要认证|需要进行身份验证"
    r"|.* (?:setup|installer|setup wizard|installationsassistent|kurulumu))$"
)
# Product names can also be browser tabs or documents. Check the app when available.
_INSTALLER_APPS = re.compile(r"(?:setup|install(?:er)?)(?![a-z])")
_INSTALLER_TITLES = re.compile(
    r"^(?:(?:installation de|instalacion de|installazione di|instalacao do|usanidi wa|تثبيت) .+"
    r"|(?:setup|installation|instalar|설치) - .+|.+ - (?:instalador|kurulum yardimcisi)"
    r"|.+-installation|.+ (?:সেটআপ|の?セットアップ|설치|安装))$"
)

_PLUS = re.compile(r"(?<=[^\s+])\s*\+\s*")
_DASH_OR_SPACE = re.compile(r"(?<=[^\s-])\s*[\s-]\s*")
_KEY_ALIASES = {
    spelling: name
    for name, spellings in {
        "ctrl": "control ctl ctrll leftctrl lctrl ctrlleft leftcontrol controlleft ctrlr rightctrl "
        "rctrl ctrlright rightcontrol controlright ⌃",
        "alt": "option opt altl leftalt lalt altleft altr rightalt ralt altright ⌥",
        "alt_gr": "altgr altgraph",
        "shift": "shiftl leftshift lshift shiftleft shiftr rightshift rshift shiftright ⇧",
        "cmd": "command cmdl leftcmd cmdr rightcmd leftcommand rightcommand ⌘",
        "win": "windows super meta winkey windowskey superl superr leftwin rightwin lwin rwin "
        "metaleft metaright start ⊞",
        "enter": "return ret kpenter numpadenter ↵ ⏎",
        "space": "spacebar spacekey",
        "delete": "del forwarddelete ⌦",
    }.items()
    for spelling in spellings.split()
}
_CLOSING = (
    {"alt", "f4"}, {"alt_gr", "f4"}, {"ctrl", "f4"},
    {"cmd", "q"}, {"mod", "q"}, {"ctrl", "q"}, {"win", "q"},
    {"cmd", "w"}, {"mod", "w"}, {"ctrl", "w"}, {"win", "w"},
    {"cmd", "shift", "w"}, {"mod", "shift", "w"}, {"ctrl", "shift", "w"}, {"win", "shift", "w"},
)  # fmt: skip
_ENTER = {"enter", "return"}
_LAUNCHERS = (  # fmt: skip
    ({"win", "r"}, "This opens the run dialog, where typed text can start a program."),
    ({"cmd", "r"}, "This opens the run dialog, where typed text can start a program."),
    ({"win", "x"}, "This opens a system menu with administrative options."),
)


def _collapse_key(part: str) -> str:
    lowered = part.lower()
    return re.sub(r"(?<=\w)[\s_-]+(?=\w)|_", "", lowered) if len(part) > 1 else lowered


def _canonical_key(part: str) -> str:
    collapsed = _collapse_key(part)
    return _KEY_ALIASES.get(collapsed, collapsed)


def _normalize_keys(raw_keys: Any) -> set[str]:
    """Normalize key names and compound shortcuts to match PynputActuator._names()."""
    if not isinstance(raw_keys, (list, tuple, set)):
        return set()
    normalized: set[str] = set()
    for raw in raw_keys:
        spelled = str(raw).strip()
        if not spelled:
            continue
        parts = [spelled] if len(spelled) == 1 else _PLUS.split(spelled)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            collapsed = _collapse_key(part)
            if collapsed in _KEY_ALIASES:
                normalized.add(_KEY_ALIASES[collapsed])
            elif len(part) > 1 and _DASH_OR_SPACE.search(part):
                for token in _DASH_OR_SPACE.split(part):
                    if token.strip():
                        normalized.add(_canonical_key(token.strip()))
            else:
                normalized.add(collapsed)
    return normalized


def _truthy(value: object) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


@dataclass(frozen=True)
class PolicyDecision:
    """forbidden means that only the user may do it, also when risky actions are allowed."""

    risky: bool
    confirmation_required: bool
    reason: str = ""
    forbidden: bool = False


def press_risk(name: str, role: str = "", *, closes_window: bool = False) -> str:
    """What pressing a control with this name can do, or nothing when it is harmless."""
    if closes_window:
        return _UNSAVED
    plain = " ".join(fold(name).split())
    if _COORD.match(plain):
        return _UNIDENTIFIED
    if role in _CHOICES or (role == "link" and len(plain.split()) > _LINK_WORDS):
        return ""
    return next((reason for reason, verbs in _RISKS if verbs.search(plain)), "")


def is_system_dialog(window: Window | None) -> bool:
    if window is None:
        return False
    app = fold(window.app).strip()
    title = fold(window.title).strip()
    return bool(
        _SYSTEM_APPS.match(app)
        or _SYSTEM_TITLES.match(title)
        or ((not app or _INSTALLER_APPS.search(app)) and _INSTALLER_TITLES.match(title))
    )


class SafetyPolicy:
    def __init__(self, *, yolo: bool = False, dry_run: bool = False) -> None:
        self.yolo = yolo
        self.dry_run = dry_run

    def judge(
        self,
        deed: Deed,
        *,
        name: str = "",
        role: str = "",
        text: str = "",
        keys: tuple[str, ...] = (),
        window: Window | None = None,
        closes_window: bool = False,
    ) -> PolicyDecision:
        """Judge what is about to happen.

        name and role belong to the control that is pressed or typed into, or that has the focus
        while keys are pressed. window is the one that gets the input.
        """
        if deed != "open" and is_system_dialog(window):
            reason = "Only you may answer a system window that asks for a permission or a password."
            return PolicyDecision(True, True, reason, forbidden=True)
        normalized_keys = _normalize_keys(keys)
        reason = getattr(self, f"_{deed}")(
            name, role, text, normalized_keys, window, closes_window
        )
        return PolicyDecision(bool(reason), bool(reason) and not self.yolo, reason)

    def _press(
        self,
        name: str,
        role: str,
        _text: str,
        _keys: set[str],
        _window: Window | None,
        closes_window: bool = False,
    ) -> str:
        return press_risk(name, role, closes_window=closes_window)

    def _type(
        self,
        name: str,
        role: str,
        text: str,
        _: set[str],
        window: Window | None,
        _closes_window: bool = False,
    ) -> str:
        if _SECRET.search(fold(name)):
            return "This types into a field for a password or a payment."
        if _valid_card_number(text):
            return "The text contains the number of a payment card."
        if _COMMANDS.search(text):
            return "The text is a command that changes the whole system."
        if _in(_TERMINALS, window) or _TERMINALS.search(fold(name)):
            return "This types into a terminal, where text can run as a command."
        if ("\n" in text or "\r" in text) and _in(_MESSENGERS, window):
            return _SEND
        return ""

    def _keys(
        self,
        name: str,
        role: str,
        text: str,
        keys: set[str],
        window: Window | None,
        closes_window: bool = False,
    ) -> str:
        for known, reason in _LAUNCHERS:
            if keys == known:
                return reason
        if keys in _CLOSING:
            return _UNSAVED
        if _in(_TERMINALS, window):
            return "Keys in a terminal can run a command."
        if keys & _ENTER and _in(_MESSENGERS, window) and "search" not in fold(name):
            return _SEND
        if (
            keys & _ENTER
            and role in {"listitem", "treeitem"}
            and (_PROGRAM.search(name) or _LOCAL_EXEC.search(name))
        ):
            return "This runs the selected file."
        if keys <= _ENTER | {"space"}:
            return press_risk(name, role, closes_window=closes_window)
        if "delete" in keys and role in {"listitem", "treeitem"}:
            return _DELETE
        return ""

    def _open(self, name: str, *_: Any) -> str:
        cleaned = name.strip().strip("\"'")
        if cleaned.startswith(("\\\\", "//")):
            return "This opens a network share or remote path."
        if scheme_match := _URI_SCHEME.match(cleaned):
            scheme = scheme_match.group(1).lower()
            if scheme in _DANGEROUS_SCHEMES:
                return "This opens an external URI handler or local file URL."
            if _PROGRAM.search(cleaned) or (
                scheme in {"http", "https"} and _PROGRAM.search(urlsplit(cleaned).path)
            ):
                return "This starts a program or an installer from a file."
            return press_risk(name)
        if _PROGRAM.search(cleaned) or (
            _LOCAL_EXEC.search(cleaned) and not _JS_APP_NAMES.fullmatch(cleaned)
        ):
            return "This starts a program or an installer from a file."
        return press_risk(name)

    def _close(
        self,
        name: str,
        role: str,
        text: str,
        _: set[str],
        window: Window | None,
        _closes_window: bool = False,
    ) -> str:
        title = window.title if window else ""
        unsaved = re.match(r"[*•●]", title) or re.search(
            r"(?:\*|\((?:unsaved|modified)\)| [-–] (?:edited|bearbeitet))$", title, re.I
        )
        return _UNSAVED if unsaved else ""

    def evaluate(
        self,
        action: str,
        arguments: dict[str, Any],
        window_title: str = "",
        *,
        window_app: str = "",
        closes_window: bool = False,
    ) -> PolicyDecision:
        """Judge a tool call of a model that names what it wants to use."""
        target = str(arguments.get("target") or arguments.get("what") or "")
        x, y = arguments.get("x"), arguments.get("y")
        if not target and action == "click" and x is not None and y is not None:
            target = f"{x},{y}"
        deed: dict[str, Deed] = {
            "click": "press", "type_text": "type", "press_keys": "keys", "open": "open"
        }  # fmt: skip
        if action not in deed:
            return PolicyDecision(False, False)
        window = Window(0, title=window_title, app=window_app)
        decision = self.judge(
            deed[action],
            name=target,
            text=str(arguments.get("text") or ""),
            keys=arguments.get("keys"),
            window=window,
            closes_window=closes_window,
        )
        if action == "type_text" and _truthy(arguments.get("enter")) and not decision.risky:
            enter_decision = self.judge("keys", name=target, keys=("enter",), window=window)
            if enter_decision.risky:
                return enter_decision
        return decision


def _in(apps: re.Pattern[str], window: Window | None) -> bool:
    return window is not None and bool(apps.search(fold(f"{window.app} | {window.title}")))


def _valid_card_number(text: str) -> bool:
    for match in re.finditer(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)", text):
        digits = re.sub(r"\D", "", match.group(0))
        if not 13 <= len(digits) <= 19:
            continue
        total = 0
        parity = len(digits) % 2
        for index, digit in enumerate(digits):
            value = int(digit)
            if index % 2 == parity:
                value *= 2
                if value > 9:
                    value -= 9
            total += value
        if total % 10 == 0:
            return True
    return False
