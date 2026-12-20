"""Static overlay copy keyed by the product's supported UI locales."""

from __future__ import annotations

from PySide6.QtCore import QLocale, Qt

DEFAULT_LOCALE = "en"
PRODUCT_NAME = "localdive"

UI_STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "mic": "Mic",
        "status_idle": "Ready",
        "status_listening": "Listening",
        "status_thinking": "Thinking",
        "status_acting": "Acting",
        "status_speaking": "Speaking",
        "status_error": "Error",
        "input_placeholder": "Type a request",
        "route_act": "Action",
        "route_answer": "Answer",
        "route_ask": "Question",
        "route_show": "Guidance",
        "route_error": "Error",
        "route_failed": "Failed",
        "history_you": "You",
        "show_bar": "Show bar",
        "show_localdive": "Show localdive",
        "mute_microphone": "Mute microphone",
        "unmute_microphone": "Unmute microphone",
        "action_accessible": "Action: {label}",
        "reply_accessible": "localdive reply. Open recent exchanges",
        "session_state_accessible": "Session state",
        "live_transcript_accessible": "Live transcript",
        "message_accessible": "Message localdive",
        "reply_voice": "Reply voice",
        "voice_replies": "Voice replies",
        "close": "Close",
        "close_localdive": "Close localdive",
        "confirm_request_accessible": "Confirmation request",
        "confirm_prompt_accessible": "Confirmation prompt",
        "allow": "Allow",
        "deny": "Deny",
        "start_at_login": "Start at login",
        "settings_models": "Model settings",
        "settings_profile": "Profile",
        "settings_brain": "Language model",
        "settings_eyes": "Screen and game model",
        "settings_decider": "Action decision model",
        "settings_adapter": "Output format",
        "settings_hint": (
            "Choose models already installed in your local runtime. "
            "Restart localdive to apply changes."
        ),
        "settings_not_installed": (
            "This model is not listed by the selected runtime. "
            "Install it there before use."
        ),
        "settings_save": "Save",
        "settings_cancel": "Cancel",
        "settings_check": "Save and check",
        "settings_check_title": "Quick model check",
        "settings_check_hint": (
            "Checks each model locally once and reports answer time and memory. "
            "It does not interact with your desktop."
        ),
        "settings_saved": "Settings saved. Restart localdive to apply the model changes.",
        "quit": "Quit",
        "unknown_error": "Unknown error",
    },
    "ar": {
        "mic": "الميكروفون",
        "status_idle": "جاهز",
        "status_listening": "يستمع",
        "status_thinking": "يفكر",
        "status_acting": "ينفذ",
        "status_speaking": "يتحدث",
        "status_error": "خطأ",
        "input_placeholder": "اكتب طلبًا",
        "route_act": "إجراء",
        "route_answer": "إجابة",
        "route_ask": "سؤال",
        "route_show": "إرشاد",
        "route_error": "خطأ",
        "route_failed": "فشل",
        "history_you": "أنت",
        "show_bar": "إظهار الشريط",
        "show_localdive": "إظهار localdive",
        "mute_microphone": "كتم الميكروفون",
        "unmute_microphone": "إلغاء كتم الميكروفون",
        "action_accessible": "إجراء: {label}",
        "reply_accessible": "رد localdive. فتح المحادثات الأخيرة",
        "session_state_accessible": "حالة الجلسة",
        "live_transcript_accessible": "النص المباشر",
        "message_accessible": "مراسلة localdive",
        "reply_voice": "الرد الصوتي",
        "voice_replies": "الردود الصوتية",
        "close": "إغلاق",
        "close_localdive": "إغلاق localdive",
        "confirm_request_accessible": "طلب تأكيد",
        "confirm_prompt_accessible": "رسالة التأكيد",
        "allow": "السماح",
        "deny": "رفض",
        "start_at_login": "التشغيل عند تسجيل الدخول",
        "settings_models": "إعدادات النماذج",
        "settings_profile": "الملف",
        "settings_brain": "نموذج اللغة",
        "settings_eyes": "نموذج الشاشة والألعاب",
        "settings_decider": "نموذج اتخاذ القرار",
        "settings_adapter": "تنسيق الإخراج",
        "settings_hint": (
            "اختر نماذج مثبّتة في بيئة التشغيل المحلية. "
            "أعد تشغيل localdive لتطبيق التغييرات."
        ),
        "settings_not_installed": (
            "هذا النموذج غير موجود في قائمة بيئة التشغيل المحددة. "
            "ثبّته قبل الاستخدام."
        ),
        "settings_save": "حفظ",
        "settings_cancel": "إلغاء",
        "settings_check": "حفظ وفحص",
        "settings_check_title": "فحص سريع للنماذج",
        "settings_check_hint": (
            "يفحص كل نموذج محليًا مرة واحدة ويعرض زمن الاستجابة والذاكرة. "
            "لا يتفاعل مع سطح المكتب."
        ),
        "settings_saved": "تم حفظ الإعدادات. أعد تشغيل localdive لتطبيق تغييرات النماذج.",
        "quit": "إنهاء",
        "unknown_error": "خطأ غير معروف",
    },
    "bn": {
        "mic": "মাইক",
        "status_idle": "প্রস্তুত",
        "status_listening": "শুনছে",
        "status_thinking": "ভাবছে",
        "status_acting": "কাজ করছে",
        "status_speaking": "বলছে",
        "status_error": "ত্রুটি",
        "input_placeholder": "অনুরোধ লিখুন",
        "route_act": "কাজ",
        "route_answer": "উত্তর",
        "route_ask": "প্রশ্ন",
        "route_show": "নির্দেশনা",
        "route_error": "ত্রুটি",
        "route_failed": "ব্যর্থ",
        "history_you": "আপনি",
        "show_bar": "বার দেখান",
        "show_localdive": "localdive দেখান",
        "mute_microphone": "মাইক মিউট করুন",
        "unmute_microphone": "মাইক আনমিউট করুন",
        "action_accessible": "কাজ: {label}",
        "reply_accessible": "localdive-এর উত্তর। সাম্প্রতিক কথোপকথন খুলুন",
        "session_state_accessible": "সেশনের অবস্থা",
        "live_transcript_accessible": "লাইভ ট্রান্সক্রিপ্ট",
        "message_accessible": "localdive-কে বার্তা দিন",
        "reply_voice": "ভয়েস উত্তর",
        "voice_replies": "ভয়েস উত্তর",
        "close": "বন্ধ করুন",
        "close_localdive": "localdive বন্ধ করুন",
        "confirm_request_accessible": "নিশ্চিতকরণের অনুরোধ",
        "confirm_prompt_accessible": "নিশ্চিতকরণের বার্তা",
        "allow": "অনুমতি দিন",
        "deny": "প্রত্যাখ্যান করুন",
        "start_at_login": "লগইনে চালু করুন",
        "settings_models": "মডেল সেটিংস",
        "settings_profile": "প্রোফাইল",
        "settings_brain": "ভাষার মডেল",
        "settings_eyes": "স্ক্রিন ও গেম মডেল",
        "settings_decider": "কাজের সিদ্ধান্তের মডেল",
        "settings_adapter": "আউটপুট ফরম্যাট",
        "settings_hint": (
            "আপনার স্থানীয় রানটাইমে ইনস্টল করা মডেল বেছে নিন। "
            "পরিবর্তন প্রয়োগ করতে localdive পুনরায় চালু করুন।"
        ),
        "settings_not_installed": "এই মডেলটি নির্বাচিত রানটাইমে নেই। ব্যবহারের আগে সেখানে ইনস্টল করুন।",
        "settings_save": "সংরক্ষণ",
        "settings_cancel": "বাতিল",
        "settings_check": "সংরক্ষণ ও পরীক্ষা",
        "settings_check_title": "মডেলের দ্রুত পরীক্ষা",
        "settings_check_hint": (
            "প্রতিটি মডেল একবার স্থানীয়ভাবে পরীক্ষা করে উত্তর দেওয়ার সময় ও মেমরির তথ্য দেখায়। "
            "ডেস্কটপে কোনো কাজ করে না।"
        ),
        "settings_saved": "সেটিংস সংরক্ষিত হয়েছে। মডেল পরিবর্তন প্রয়োগ করতে localdive পুনরায় চালু করুন।",
        "quit": "প্রস্থান করুন",
        "unknown_error": "অজানা ত্রুটি",
    },
    "de": {
        "mic": "Mikrofon",
        "status_idle": "Bereit",
        "status_listening": "Hört zu",
        "status_thinking": "Denkt nach",
        "status_acting": "Führt aus",
        "status_speaking": "Spricht",
        "status_error": "Fehler",
        "input_placeholder": "Anfrage eingeben",
        "route_act": "Aktion",
        "route_answer": "Antwort",
        "route_ask": "Frage",
        "route_show": "Anleitung",
        "route_error": "Fehler",
        "route_failed": "Fehlgeschlagen",
        "history_you": "Sie",
        "show_bar": "Leiste anzeigen",
        "show_localdive": "localdive anzeigen",
        "mute_microphone": "Mikrofon stummschalten",
        "unmute_microphone": "Stummschaltung aufheben",
        "action_accessible": "Aktion: {label}",
        "reply_accessible": "localdive-Antwort. Letzte Unterhaltungen öffnen",
        "session_state_accessible": "Sitzungsstatus",
        "live_transcript_accessible": "Live-Transkript",
        "message_accessible": "Nachricht an localdive",
        "reply_voice": "Sprachantwort",
        "voice_replies": "Sprachantworten",
        "close": "Schließen",
        "close_localdive": "localdive schließen",
        "confirm_request_accessible": "Bestätigungsanfrage",
        "confirm_prompt_accessible": "Bestätigungsfrage",
        "allow": "Zulassen",
        "deny": "Ablehnen",
        "start_at_login": "Bei Anmeldung starten",
        "settings_models": "Modelleinstellungen",
        "settings_profile": "Profil",
        "settings_brain": "Sprachmodell",
        "settings_eyes": "Bildschirm- und Spielmodell",
        "settings_decider": "Entscheidungsmodell",
        "settings_adapter": "Ausgabeformat",
        "settings_hint": (
            "Wähle Modelle, die in deiner lokalen Laufzeit installiert sind. "
            "Starte localdive neu, um Änderungen anzuwenden."
        ),
        "settings_not_installed": (
            "Dieses Modell ist in der ausgewählten Laufzeit nicht vorhanden. "
            "Installiere es vor der Verwendung."
        ),
        "settings_save": "Speichern",
        "settings_cancel": "Abbrechen",
        "settings_check": "Speichern und prüfen",
        "settings_check_title": "Schnelltest der Modelle",
        "settings_check_hint": (
            "Prüft jedes Modell einmal lokal und zeigt Antwortzeit und Speicherbelegung. "
            "Es werden keine Desktop-Aktionen ausgeführt."
        ),
        "settings_saved": (
            "Einstellungen gespeichert. Starte localdive neu, "
            "um die Modelländerungen anzuwenden."
        ),
        "quit": "Beenden",
        "unknown_error": "Unbekannter Fehler",
    },
    "es": {
        "mic": "Micrófono",
        "status_idle": "Listo",
        "status_listening": "Escuchando",
        "status_thinking": "Pensando",
        "status_acting": "Actuando",
        "status_speaking": "Hablando",
        "status_error": "Error",
        "input_placeholder": "Escriba una solicitud",
        "route_act": "Acción",
        "route_answer": "Respuesta",
        "route_ask": "Pregunta",
        "route_show": "Guía",
        "route_error": "Error",
        "route_failed": "Fallido",
        "history_you": "Tú",
        "show_bar": "Mostrar barra",
        "show_localdive": "Mostrar localdive",
        "mute_microphone": "Silenciar micrófono",
        "unmute_microphone": "Activar micrófono",
        "action_accessible": "Acción: {label}",
        "reply_accessible": "Respuesta de localdive. Abrir conversaciones recientes",
        "session_state_accessible": "Estado de la sesión",
        "live_transcript_accessible": "Transcripción en directo",
        "message_accessible": "Escribir a localdive",
        "reply_voice": "Respuesta de voz",
        "voice_replies": "Respuestas de voz",
        "close": "Cerrar",
        "close_localdive": "Cerrar localdive",
        "confirm_request_accessible": "Solicitud de confirmación",
        "confirm_prompt_accessible": "Mensaje de confirmación",
        "allow": "Permitir",
        "deny": "Denegar",
        "start_at_login": "Iniciar al abrir sesión",
        "settings_models": "Configuración de modelos",
        "settings_profile": "Perfil",
        "settings_brain": "Modelo de lenguaje",
        "settings_eyes": "Modelo de pantalla y juegos",
        "settings_decider": "Modelo de decisión de acciones",
        "settings_adapter": "Formato de salida",
        "settings_hint": (
            "Elige modelos instalados en tu entorno local. "
            "Reinicia localdive para aplicar los cambios."
        ),
        "settings_not_installed": (
            "Este modelo no aparece en el entorno seleccionado. "
            "Instálalo antes de usarlo."
        ),
        "settings_save": "Guardar",
        "settings_cancel": "Cancelar",
        "settings_check": "Guardar y comprobar",
        "settings_check_title": "Comprobación rápida de modelos",
        "settings_check_hint": (
            "Prueba cada modelo local una vez e informa del tiempo de respuesta y la memoria. "
            "No realiza acciones en el escritorio."
        ),
        "settings_saved": (
            "Se guardó la configuración. Reinicia localdive "
            "para aplicar los cambios de modelo."
        ),
        "quit": "Salir",
        "unknown_error": "Error desconocido",
    },
    "fr": {
        "mic": "Micro",
        "status_idle": "Prêt",
        "status_listening": "Écoute",
        "status_thinking": "Réflexion",
        "status_acting": "Exécution",
        "status_speaking": "Parle",
        "status_error": "Erreur",
        "input_placeholder": "Saisissez une demande",
        "route_act": "Action",
        "route_answer": "Réponse",
        "route_ask": "Question",
        "route_show": "Guide",
        "route_error": "Erreur",
        "route_failed": "Échec",
        "history_you": "Vous",
        "show_bar": "Afficher la barre",
        "show_localdive": "Afficher localdive",
        "mute_microphone": "Couper le micro",
        "unmute_microphone": "Réactiver le micro",
        "action_accessible": "Action : {label}",
        "reply_accessible": "Réponse de localdive. Ouvrir les échanges récents",
        "session_state_accessible": "État de la session",
        "live_transcript_accessible": "Transcription en direct",
        "message_accessible": "Écrire à localdive",
        "reply_voice": "Réponse vocale",
        "voice_replies": "Réponses vocales",
        "close": "Fermer",
        "close_localdive": "Fermer localdive",
        "confirm_request_accessible": "Demande de confirmation",
        "confirm_prompt_accessible": "Message de confirmation",
        "allow": "Autoriser",
        "deny": "Refuser",
        "start_at_login": "Lancer à l’ouverture de session",
        "settings_models": "Paramètres des modèles",
        "settings_profile": "Profil",
        "settings_brain": "Modèle de langage",
        "settings_eyes": "Modèle d’écran et de jeu",
        "settings_decider": "Modèle de décision des actions",
        "settings_adapter": "Format de sortie",
        "settings_hint": (
            "Choisissez des modèles installés dans votre moteur local. "
            "Redémarrez localdive pour appliquer les changements."
        ),
        "settings_not_installed": (
            "Ce modèle n’est pas répertorié par le moteur sélectionné. "
            "Installez-le avant de l’utiliser."
        ),
        "settings_save": "Enregistrer",
        "settings_cancel": "Annuler",
        "settings_check": "Enregistrer et vérifier",
        "settings_check_title": "Vérification rapide des modèles",
        "settings_check_hint": (
            "Teste chaque modèle local une fois et indique le temps de réponse et la mémoire. "
            "Aucune action sur le bureau."
        ),
        "settings_saved": (
            "Paramètres enregistrés. Redémarrez localdive "
            "pour appliquer les changements de modèle."
        ),
        "quit": "Quitter",
        "unknown_error": "Erreur inconnue",
    },
    "hi": {
        "mic": "माइक",
        "status_idle": "तैयार",
        "status_listening": "सुन रहा है",
        "status_thinking": "सोच रहा है",
        "status_acting": "काम कर रहा है",
        "status_speaking": "बोल रहा है",
        "status_error": "त्रुटि",
        "input_placeholder": "अनुरोध लिखें",
        "route_act": "कार्रवाई",
        "route_answer": "जवाब",
        "route_ask": "सवाल",
        "route_show": "मार्गदर्शन",
        "route_error": "त्रुटि",
        "route_failed": "विफल",
        "history_you": "आप",
        "show_bar": "बार दिखाएँ",
        "show_localdive": "localdive दिखाएँ",
        "mute_microphone": "माइक म्यूट करें",
        "unmute_microphone": "माइक अनम्यूट करें",
        "action_accessible": "कार्रवाई: {label}",
        "reply_accessible": "localdive का जवाब। हाल की बातचीत खोलें",
        "session_state_accessible": "सत्र की स्थिति",
        "live_transcript_accessible": "लाइव ट्रांसक्रिप्ट",
        "message_accessible": "localdive को संदेश भेजें",
        "reply_voice": "आवाज़ में जवाब",
        "voice_replies": "आवाज़ में जवाब",
        "close": "बंद करें",
        "close_localdive": "localdive बंद करें",
        "confirm_request_accessible": "पुष्टि का अनुरोध",
        "confirm_prompt_accessible": "पुष्टि संदेश",
        "allow": "अनुमति दें",
        "deny": "अस्वीकार करें",
        "start_at_login": "लॉगिन पर शुरू करें",
        "settings_models": "मॉडल सेटिंग",
        "settings_profile": "प्रोफ़ाइल",
        "settings_brain": "भाषा मॉडल",
        "settings_eyes": "स्क्रीन और गेम मॉडल",
        "settings_decider": "कार्रवाई निर्णय मॉडल",
        "settings_adapter": "आउटपुट प्रारूप",
        "settings_hint": (
            "अपने स्थानीय रनटाइम में इंस्टॉल किए गए मॉडल चुनें। "
            "बदलाव लागू करने के लिए localdive पुनः शुरू करें।"
        ),
        "settings_not_installed": "यह मॉडल चुने गए रनटाइम में सूचीबद्ध नहीं है। उपयोग से पहले इसे इंस्टॉल करें।",
        "settings_save": "सहेजें",
        "settings_cancel": "रद्द करें",
        "settings_check": "सहेजें और जाँचें",
        "settings_check_title": "मॉडल की त्वरित जाँच",
        "settings_check_hint": (
            "हर मॉडल को एक बार स्थानीय रूप से जाँचता है और उत्तर का समय व मेमोरी दिखाता है। "
            "डेस्कटॉप पर कोई कार्रवाई नहीं करता।"
        ),
        "settings_saved": "सेटिंग सहेजी गई। मॉडल बदलाव लागू करने के लिए localdive पुनः शुरू करें।",
        "quit": "बाहर निकलें",
        "unknown_error": "अज्ञात त्रुटि",
    },
    "it": {
        "mic": "Microfono",
        "status_idle": "Pronto",
        "status_listening": "In ascolto",
        "status_thinking": "Elaborazione",
        "status_acting": "In esecuzione",
        "status_speaking": "Riproduzione vocale",
        "status_error": "Errore",
        "input_placeholder": "Scrivi una richiesta",
        "route_act": "Azione",
        "route_answer": "Risposta",
        "route_ask": "Domanda",
        "route_show": "Guida",
        "route_error": "Errore",
        "route_failed": "Non riuscito",
        "history_you": "Tu",
        "show_bar": "Mostra barra",
        "show_localdive": "Mostra localdive",
        "mute_microphone": "Disattiva microfono",
        "unmute_microphone": "Attiva microfono",
        "action_accessible": "Azione: {label}",
        "reply_accessible": "Risposta di localdive. Apri le conversazioni recenti",
        "session_state_accessible": "Stato della sessione",
        "live_transcript_accessible": "Trascrizione in tempo reale",
        "message_accessible": "Scrivi a localdive",
        "reply_voice": "Risposta vocale",
        "voice_replies": "Risposte vocali",
        "close": "Chiudi",
        "close_localdive": "Chiudi localdive",
        "confirm_request_accessible": "Richiesta di conferma",
        "confirm_prompt_accessible": "Messaggio di conferma",
        "allow": "Consenti",
        "deny": "Nega",
        "start_at_login": "Avvia all’accesso",
        "settings_models": "Impostazioni modelli",
        "settings_profile": "Profilo",
        "settings_brain": "Modello linguistico",
        "settings_eyes": "Modello per schermo e giochi",
        "settings_decider": "Modello per le decisioni",
        "settings_adapter": "Formato di output",
        "settings_hint": (
            "Scegli modelli installati nel runtime locale. "
            "Riavvia localdive per applicare le modifiche."
        ),
        "settings_not_installed": (
            "Questo modello non è presente nel runtime selezionato. "
            "Installalo prima di usarlo."
        ),
        "settings_save": "Salva",
        "settings_cancel": "Annulla",
        "settings_check": "Salva e verifica",
        "settings_check_title": "Controllo rapido dei modelli",
        "settings_check_hint": (
            "Prova ogni modello locale una volta e mostra il tempo di risposta e la memoria. "
            "Non interagisce con il desktop."
        ),
        "settings_saved": (
            "Impostazioni salvate. Riavvia localdive "
            "per applicare le modifiche ai modelli."
        ),
        "quit": "Esci",
        "unknown_error": "Errore sconosciuto",
    },
    "ja": {
        "mic": "マイク",
        "status_idle": "準備完了",
        "status_listening": "聞き取り中",
        "status_thinking": "考えています",
        "status_acting": "操作中",
        "status_speaking": "応答中",
        "status_error": "エラー",
        "input_placeholder": "依頼を入力",
        "route_act": "操作",
        "route_answer": "回答",
        "route_ask": "質問",
        "route_show": "案内",
        "route_error": "エラー",
        "route_failed": "失敗",
        "history_you": "あなた",
        "show_bar": "バーを表示",
        "show_localdive": "localdive を表示",
        "mute_microphone": "マイクをミュート",
        "unmute_microphone": "マイクのミュートを解除",
        "action_accessible": "操作：{label}",
        "reply_accessible": "localdive の回答。最近のやり取りを開く",
        "session_state_accessible": "セッションの状態",
        "live_transcript_accessible": "ライブ文字起こし",
        "message_accessible": "localdive にメッセージ",
        "reply_voice": "音声回答",
        "voice_replies": "音声回答",
        "close": "閉じる",
        "close_localdive": "localdive を閉じる",
        "confirm_request_accessible": "確認リクエスト",
        "confirm_prompt_accessible": "確認メッセージ",
        "allow": "許可",
        "deny": "拒否",
        "start_at_login": "ログイン時に起動",
        "settings_models": "モデル設定",
        "settings_profile": "プロファイル",
        "settings_brain": "言語モデル",
        "settings_eyes": "画面・ゲームモデル",
        "settings_decider": "操作決定モデル",
        "settings_adapter": "出力形式",
        "settings_hint": (
            "ローカルランタイムにインストール済みのモデルを選択してください。"
            "変更の適用にはlocaldiveの再起動が必要です。"
        ),
        "settings_not_installed": (
            "選択したランタイムにこのモデルはありません。"
            "使用前にインストールしてください。"
        ),
        "settings_save": "保存",
        "settings_cancel": "キャンセル",
        "settings_check": "保存して確認",
        "settings_check_title": "モデルのクイックチェック",
        "settings_check_hint": (
            "各モデルをローカルで1回ずつ確認し、応答時間とメモリ使用量を表示します。"
            "デスクトップは操作しません。"
        ),
        "settings_saved": (
            "設定を保存しました。モデルの変更を適用するには"
            "localdiveを再起動してください。"
        ),
        "quit": "終了",
        "unknown_error": "不明なエラー",
    },
    "ko": {
        "mic": "마이크",
        "status_idle": "준비됨",
        "status_listening": "듣는 중",
        "status_thinking": "생각하는 중",
        "status_acting": "작업 중",
        "status_speaking": "말하는 중",
        "status_error": "오류",
        "input_placeholder": "요청 입력",
        "route_act": "작업",
        "route_answer": "답변",
        "route_ask": "질문",
        "route_show": "안내",
        "route_error": "오류",
        "route_failed": "실패",
        "history_you": "사용자",
        "show_bar": "바 표시",
        "show_localdive": "localdive 표시",
        "mute_microphone": "마이크 음소거",
        "unmute_microphone": "마이크 음소거 해제",
        "action_accessible": "작업: {label}",
        "reply_accessible": "localdive 답변. 최근 대화 열기",
        "session_state_accessible": "세션 상태",
        "live_transcript_accessible": "실시간 받아쓰기",
        "message_accessible": "localdive에 메시지 보내기",
        "reply_voice": "음성 답변",
        "voice_replies": "음성 답변",
        "close": "닫기",
        "close_localdive": "localdive 닫기",
        "confirm_request_accessible": "확인 요청",
        "confirm_prompt_accessible": "확인 메시지",
        "allow": "허용",
        "deny": "거부",
        "start_at_login": "로그인할 때 시작",
        "settings_models": "모델 설정",
        "settings_profile": "프로필",
        "settings_brain": "언어 모델",
        "settings_eyes": "화면 및 게임 모델",
        "settings_decider": "동작 결정 모델",
        "settings_adapter": "출력 형식",
        "settings_hint": (
            "로컬 런타임에 설치된 모델을 선택하세요. "
            "변경 사항을 적용하려면 localdive를 다시 시작하세요."
        ),
        "settings_not_installed": "선택한 런타임에 이 모델이 없습니다. 사용하기 전에 설치하세요.",
        "settings_save": "저장",
        "settings_cancel": "취소",
        "settings_check": "저장 후 확인",
        "settings_check_title": "모델 빠른 확인",
        "settings_check_hint": (
            "각 모델을 로컬에서 한 번씩 확인하고 응답 시간과 메모리 사용량을 표시합니다. "
            "데스크톱은 조작하지 않습니다."
        ),
        "settings_saved": (
            "설정을 저장했습니다. 모델 변경 사항을 적용하려면 "
            "localdive를 다시 시작하세요."
        ),
        "quit": "종료",
        "unknown_error": "알 수 없는 오류",
    },
    "pt-BR": {
        "mic": "Microfone",
        "status_idle": "Pronto",
        "status_listening": "Ouvindo",
        "status_thinking": "Pensando",
        "status_acting": "Executando",
        "status_speaking": "Falando",
        "status_error": "Erro",
        "input_placeholder": "Digite uma solicitação",
        "route_act": "Ação",
        "route_answer": "Resposta",
        "route_ask": "Pergunta",
        "route_show": "Orientação",
        "route_error": "Erro",
        "route_failed": "Falhou",
        "history_you": "Você",
        "show_bar": "Mostrar barra",
        "show_localdive": "Mostrar localdive",
        "mute_microphone": "Desativar microfone",
        "unmute_microphone": "Ativar microfone",
        "action_accessible": "Ação: {label}",
        "reply_accessible": "Resposta do localdive. Abrir conversas recentes",
        "session_state_accessible": "Estado da sessão",
        "live_transcript_accessible": "Transcrição ao vivo",
        "message_accessible": "Enviar mensagem ao localdive",
        "reply_voice": "Resposta por voz",
        "voice_replies": "Respostas por voz",
        "close": "Fechar",
        "close_localdive": "Fechar localdive",
        "confirm_request_accessible": "Solicitação de confirmação",
        "confirm_prompt_accessible": "Mensagem de confirmação",
        "allow": "Permitir",
        "deny": "Negar",
        "start_at_login": "Iniciar ao entrar",
        "settings_models": "Configurações de modelos",
        "settings_profile": "Perfil",
        "settings_brain": "Modelo de linguagem",
        "settings_eyes": "Modelo de tela e jogos",
        "settings_decider": "Modelo de decisão de ações",
        "settings_adapter": "Formato de saída",
        "settings_hint": (
            "Escolha modelos instalados no runtime local. "
            "Reinicie o localdive para aplicar as alterações."
        ),
        "settings_not_installed": (
            "Este modelo não está listado no runtime selecionado. "
            "Instale-o antes de usar."
        ),
        "settings_save": "Salvar",
        "settings_cancel": "Cancelar",
        "settings_check": "Salvar e verificar",
        "settings_check_title": "Verificação rápida dos modelos",
        "settings_check_hint": (
            "Testa cada modelo local uma vez e informa o tempo de resposta e a memória. "
            "Não interage com a área de trabalho."
        ),
        "settings_saved": (
            "Configurações salvas. Reinicie o localdive "
            "para aplicar as alterações de modelo."
        ),
        "quit": "Sair",
        "unknown_error": "Erro desconhecido",
    },
    "sw": {
        "mic": "Maikrofoni",
        "status_idle": "Tayari",
        "status_listening": "Inasikiliza",
        "status_thinking": "Inafikiria",
        "status_acting": "Inatekeleza",
        "status_speaking": "Inazungumza",
        "status_error": "Hitilafu",
        "input_placeholder": "Andika ombi",
        "route_act": "Kitendo",
        "route_answer": "Jibu",
        "route_ask": "Swali",
        "route_show": "Mwongozo",
        "route_error": "Hitilafu",
        "route_failed": "Imeshindwa",
        "history_you": "Wewe",
        "show_bar": "Onyesha upau",
        "show_localdive": "Onyesha localdive",
        "mute_microphone": "Nyamazisha maikrofoni",
        "unmute_microphone": "Washa sauti ya maikrofoni",
        "action_accessible": "Kitendo: {label}",
        "reply_accessible": "Jibu la localdive. Fungua mazungumzo ya hivi karibuni",
        "session_state_accessible": "Hali ya kipindi",
        "live_transcript_accessible": "Nakala ya moja kwa moja",
        "message_accessible": "Tuma ujumbe kwa localdive",
        "reply_voice": "Jibu la sauti",
        "voice_replies": "Majibu ya sauti",
        "close": "Funga",
        "close_localdive": "Funga localdive",
        "confirm_request_accessible": "Ombi la uthibitisho",
        "confirm_prompt_accessible": "Ujumbe wa uthibitisho",
        "allow": "Ruhusu",
        "deny": "Kataa",
        "start_at_login": "Anza unapoingia",
        "settings_models": "Mipangilio ya modeli",
        "settings_profile": "Wasifu",
        "settings_brain": "Modeli ya lugha",
        "settings_eyes": "Modeli ya skrini na michezo",
        "settings_decider": "Modeli ya maamuzi ya vitendo",
        "settings_adapter": "Muundo wa matokeo",
        "settings_hint": (
            "Chagua modeli zilizosakinishwa kwenye runtime yako ya ndani. "
            "Anzisha upya localdive ili kutumia mabadiliko."
        ),
        "settings_not_installed": (
            "Modeli hii haijaorodheshwa kwenye runtime iliyochaguliwa. "
            "Isakinishe kabla ya kuitumia."
        ),
        "settings_save": "Hifadhi",
        "settings_cancel": "Ghairi",
        "settings_check": "Hifadhi na kagua",
        "settings_check_title": "Ukaguzi wa haraka wa modeli",
        "settings_check_hint": (
            "Hukagua kila modeli ya ndani mara moja na kuonyesha muda wa kujibu na kumbukumbu. "
            "Haiingiliani na eneo-kazi."
        ),
        "settings_saved": (
            "Mipangilio imehifadhiwa. Anzisha upya localdive "
            "ili kutumia mabadiliko ya modeli."
        ),
        "quit": "Ondoka",
        "unknown_error": "Hitilafu isiyojulikana",
    },
    "tr": {
        "mic": "Mikrofon",
        "status_idle": "Hazır",
        "status_listening": "Dinliyor",
        "status_thinking": "Düşünüyor",
        "status_acting": "Uyguluyor",
        "status_speaking": "Konuşuyor",
        "status_error": "Hata",
        "input_placeholder": "Bir istek yazın",
        "route_act": "Eylem",
        "route_answer": "Yanıt",
        "route_ask": "Soru",
        "route_show": "Yönlendirme",
        "route_error": "Hata",
        "route_failed": "Başarısız",
        "history_you": "Siz",
        "show_bar": "Çubuğu göster",
        "show_localdive": "localdive'ı göster",
        "mute_microphone": "Mikrofonu sessize al",
        "unmute_microphone": "Mikrofonun sesini aç",
        "action_accessible": "Eylem: {label}",
        "reply_accessible": "localdive yanıtı. Son konuşmaları açın",
        "session_state_accessible": "Oturum durumu",
        "live_transcript_accessible": "Canlı döküm",
        "message_accessible": "localdive'a mesaj yazın",
        "reply_voice": "Sesli yanıt",
        "voice_replies": "Sesli yanıtlar",
        "close": "Kapat",
        "close_localdive": "localdive'ı kapat",
        "confirm_request_accessible": "Onay isteği",
        "confirm_prompt_accessible": "Onay sorusu",
        "allow": "İzin ver",
        "deny": "Reddet",
        "start_at_login": "Oturum açılışında başlat",
        "settings_models": "Model ayarları",
        "settings_profile": "Profil",
        "settings_brain": "Dil modeli",
        "settings_eyes": "Ekran ve oyun modeli",
        "settings_decider": "Eylem karar modeli",
        "settings_adapter": "Çıktı biçimi",
        "settings_hint": (
            "Yerel çalışma ortamınızda kurulu modelleri seçin. "
            "Değişiklikleri uygulamak için localdive'ı yeniden başlatın."
        ),
        "settings_not_installed": (
            "Bu model seçili çalışma ortamında bulunamadı. "
            "Kullanmadan önce yükleyin."
        ),
        "settings_save": "Kaydet",
        "settings_cancel": "İptal",
        "settings_check": "Kaydet ve kontrol et",
        "settings_check_title": "Hızlı model kontrolü",
        "settings_check_hint": (
            "Her modeli yerel olarak bir kez test eder; yanıt süresini ve "
            "bellek kullanımını gösterir. "
            "Masaüstünde işlem yapmaz."
        ),
        "settings_saved": (
            "Ayarlar kaydedildi. Model değişikliklerini uygulamak için "
            "localdive'ı yeniden başlatın."
        ),
        "quit": "Çıkış",
        "unknown_error": "Bilinmeyen hata",
    },
    "zh-CN": {
        "mic": "麦克风",
        "status_idle": "就绪",
        "status_listening": "正在聆听",
        "status_thinking": "正在思考",
        "status_acting": "正在操作",
        "status_speaking": "正在回复",
        "status_error": "错误",
        "input_placeholder": "输入请求",
        "route_act": "操作",
        "route_answer": "回答",
        "route_ask": "提问",
        "route_show": "指引",
        "route_error": "错误",
        "route_failed": "失败",
        "history_you": "你",
        "show_bar": "显示栏",
        "show_localdive": "显示 localdive",
        "mute_microphone": "麦克风静音",
        "unmute_microphone": "取消麦克风静音",
        "action_accessible": "操作：{label}",
        "reply_accessible": "localdive 回复。打开最近的对话",
        "session_state_accessible": "会话状态",
        "live_transcript_accessible": "实时转写",
        "message_accessible": "给 localdive 发消息",
        "reply_voice": "语音回复",
        "voice_replies": "语音回复",
        "close": "关闭",
        "close_localdive": "关闭 localdive",
        "confirm_request_accessible": "确认请求",
        "confirm_prompt_accessible": "确认提示",
        "allow": "允许",
        "deny": "拒绝",
        "start_at_login": "登录时启动",
        "settings_models": "模型设置",
        "settings_profile": "配置",
        "settings_brain": "语言模型",
        "settings_eyes": "屏幕和游戏模型",
        "settings_decider": "操作决策模型",
        "settings_adapter": "输出格式",
        "settings_hint": "请选择本地运行环境中已安装的模型。重启 localdive 后应用更改。",
        "settings_not_installed": "所选运行环境中未列出此模型。请先安装再使用。",
        "settings_save": "保存",
        "settings_cancel": "取消",
        "settings_check": "保存并检查",
        "settings_check_title": "模型快速检查",
        "settings_check_hint": "每个模型在本地测试一次，并显示响应时间和内存使用情况。不操作桌面。",
        "settings_saved": "设置已保存。重启 localdive 后应用模型更改。",
        "quit": "退出",
        "unknown_error": "未知错误",
    },
}

SUPPORTED_LOCALES = tuple(UI_STRINGS)
STRING_KEYS = frozenset(UI_STRINGS[DEFAULT_LOCALE])
MIC_LABELS = {locale: values["mic"] for locale, values in UI_STRINGS.items()}


# Bare language codes (as set by the `language` config key) for languages the
# overlay ships only in one regional variant. Only the bare code maps here:
# other regions such as pt_PT or zh_TW keep falling back to English.
_BARE_LANGUAGE_LOCALES = {"pt": "pt-BR", "zh": "zh-CN"}


def resolve_locale(locale: str) -> str:
    """Map an OS locale name to one of the overlay's shipped locales."""
    normalized = str(locale).split(".", 1)[0].split("@", 1)[0].replace("_", "-")
    exact = {code.casefold(): code for code in SUPPORTED_LOCALES}
    if normalized.casefold() in exact:
        return exact[normalized.casefold()]
    if normalized.casefold() in _BARE_LANGUAGE_LOCALES:
        return _BARE_LANGUAGE_LOCALES[normalized.casefold()]
    language = normalized.split("-", 1)[0].casefold()
    return exact.get(language, DEFAULT_LOCALE)


def system_locale() -> str:
    """Resolve the locale Qt selected from the current operating system environment."""
    return resolve_locale(QLocale.system().name())


def layout_direction(locale: str) -> Qt.LayoutDirection:
    """Return the reading direction for one resolved overlay locale."""
    return QLocale(resolve_locale(locale)).textDirection()


def text(locale: str, key: str) -> str:
    """Return one localized overlay string."""
    return UI_STRINGS[resolve_locale(locale)][key]


def format_text(locale: str, key: str, **values: str) -> str:
    """Return one localized overlay string with named placeholders filled."""
    return text(locale, key).format(**values)


def mic_label(locale: str) -> str:
    """Return the mic chip label for a locale name."""
    return text(locale, "mic")
