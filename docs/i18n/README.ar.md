<div dir="rtl">

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../brand/png/localdive-banner-dark.png">
    <img src="../brand/png/localdive-banner.png" alt="localdive: تحدّث إلى حاسوبك. يستمع ويجيب وينفّذ المهمة." width="1280">
  </picture>
</p>

<h1 align="center">localdive</h1>

<p align="center"><strong>البديل المحلي بالكامل والمجاني ومفتوح المصدر لـ OpenAI Skydive.</strong></p>

<p align="center">تحدّث إلى حاسوبك. يستمع ويجيب وينفّذ المهمة باستخدام نماذج محلية على جهازك.</p>

<!-- mcp-name: io.github.EschatiaLabs/localdive -->
<p align="center">
  <a href="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml"><img src="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.apache.org/licenses/LICENSE-2.0"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="الرخصة"></a>
  <img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776ab" alt="Python 3.11 و3.12 و3.13">
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows%20%7C%20Linux-176b58" alt="macOS وWindows وLinux">
  <a href="https://www.npmjs.com/package/localdive"><img src="https://img.shields.io/npm/v/localdive?label=npm" alt="إصدار npm"></a>
  <a href="https://github.com/EschatiaLabs/localdive/stargazers"><img src="https://img.shields.io/github/stars/EschatiaLabs/localdive?style=flat" alt="النجوم"></a>
  <a href="https://github.com/EschatiaLabs/localdive/discussions"><img src="https://img.shields.io/badge/GitHub-Discussions-blue" alt="النقاشات"></a>
  <a href="https://localdive.mertkayacs.com"><img src="https://img.shields.io/badge/site-localdive.mertkayacs.com-176b58" alt="الموقع"></a>
</p>

<p align="center">
  <a href="../../README.md">English</a>&nbsp;&nbsp;
  <a href="README.tr.md">Türkçe</a>&nbsp;&nbsp;
  <a href="README.de.md">Deutsch</a>&nbsp;&nbsp;
  <a href="README.es.md">Español</a>&nbsp;&nbsp;
  <a href="README.fr.md">Français</a>&nbsp;&nbsp;
  <a href="README.pt-BR.md">Português (Brasil)</a>&nbsp;&nbsp;
  <a href="README.ar.md"><strong>العربية</strong></a>&nbsp;&nbsp;
  <a href="README.sw.md">Kiswahili</a>&nbsp;&nbsp;
  <a href="README.hi.md">हिन्दी</a>&nbsp;&nbsp;
  <a href="README.bn.md">বাংলা</a>&nbsp;&nbsp;
  <a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;
  <a href="README.ja.md">日本語</a>&nbsp;&nbsp;
  <a href="README.ko.md">한국어</a>&nbsp;&nbsp;
  <a href="README.md"><strong>كل اللغات</strong></a>
</p>

<p align="center"><sub>Translated from English. Corrections welcome.</sub></p>

<p align="center">
  <a href="#البدء-السريع">التثبيت</a>&nbsp;&nbsp;
  <a href="#demo">عرض توضيحي</a>&nbsp;&nbsp;
  <a href="../duplex.md">صوت مزدوج الاتجاه</a>&nbsp;&nbsp;
  <a href="#كيف-يعمل">كيف يعمل</a>&nbsp;&nbsp;
  <a href="#النماذج">النماذج</a>&nbsp;&nbsp;
  <a href="../modes.md">الأوضاع</a>&nbsp;&nbsp;
  <a href="#الأسئلة-الشائعة">الأسئلة الشائعة</a>&nbsp;&nbsp;
  <a href="../../CONTRIBUTING.md">المساهمة</a>
</p>

> هل تريد دعمنا؟ لاستفسارات الرعاية: **[founders@eschatialabs.com](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive)**. نقبل أيضًا الرعاية بوحدات معالجة الرسومات (GPU).

<a id="demo"></a>

## عرض توضيحي

<p align="center">
  <a href="https://localdive.mertkayacs.com/">
    <img src="https://raw.githubusercontent.com/EschatiaLabs/localdive/media/demo/v5/ar.webp" alt="عرض لواجهة localdive الحقيقية يتضمن مقاطعة الرد وتغيير السمة وكتابة طلب وكتم الميكروفون" width="1200">
  </a>
</p>
<p align="center"><sub>واجهة حقيقية، جلسة مكتوبة مسبقًا. <a href="https://localdive.mertkayacs.com/">شاهد العرض التوضيحي المصحوب بالسرد.</a></sub></p>

## البدء السريع

ثبّت [Ollama](https://ollama.com) 0.12.11 أو إصداراً أحدث وشغّله لاستخدام ملفات تعريف النماذج الافتراضية. يقرأ نموذج القرار قيم logprobs لأول token. بعد ذلك ثبّت localdive.

أسهل طريقة للبدء على أي نظام تشغيل هي npm. يتطلب ذلك [Node.js](https://nodejs.org) 18 أو أحدث، و[uv](https://docs.astral.sh/uv/getting-started/installation/) أو pipx في `PATH`:

```sh
npx localdive
```

للاحتفاظ بالأمر `localdive`، ثبّته على مستوى النظام:

```sh
npm install -g localdive
```

يتطلب `npx localdive` و`npm install -g localdive` إصدار npm من localdive. وحتى نشره، استخدم أوامر Homebrew أو Scoop أو uv أو pipx أدناه.

### macOS

```sh
brew install eschatialabs/tap/localdive
```

إذا كان Node.js مثبتًا، يمكنك بدلًا من ذلك تشغيل `npx localdive` أو `npm install -g localdive`.

### Windows

```powershell
scoop bucket add eschatialabs https://github.com/EschatiaLabs/scoop-bucket
scoop install localdive
```

إذا كان Node.js مثبتًا، يمكنك بدلًا من ذلك تشغيل `npx localdive` أو `npm install -g localdive`.

### Linux

```sh
brew install eschatialabs/tap/localdive
```

إذا كان Node.js مثبتًا، يمكنك بدلًا من ذلك تشغيل `npx localdive` أو `npm install -g localdive`.

على Debian أو Ubuntu، ثبّت مكتبات الصوت وQt إذا كانت غير موجودة:

```sh
sudo apt install libportaudio2 libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0
```

استخدم جلسة X11. في Wayland توجد قيود على الإدخال والتقاط الشاشة في هذا الإصدار.

### أي نظام تشغيل (npm وpnpm وBun)

يتطلب هذا الخيار Node.js 18 أو إصداراً أحدث، مع وجود uv أو pipx ضمن `PATH`. إذا كان كلاهما غير موجود، يعرض المشغّل رابط صفحة تثبيت uv.

باستخدام npm، شغّله مرة واحدة أو ثبّته على مستوى النظام:

```sh
npx localdive
npm install -g localdive
```

باستخدام pnpm، شغّله مرة واحدة أو ثبّته على مستوى النظام:

```sh
pnpm dlx localdive
pnpm add -g localdive
```

باستخدام Bun:

```sh
bunx localdive
```

### من المصدر

باستخدام uv:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

باستخدام pipx:

```sh
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

راجع ملف التعريف المقترح ووافق على تنزيل النماذج:

```sh
localdive setup
```

شغّل المساعد مرة واحدة:

```sh
localdive up
```

فعّل التشغيل عند تسجيل الدخول من صينية النظام أو شريط القوائم، أو شغّل:

```sh
localdive autostart enable
```

يبقى قيد التشغيل في الخلفية ويواصل الاستماع مثل Skydive. إغلاق الشريط يخفيه فقط. من أيقونة صينية النظام أو شريط القوائم يمكنك إظهاره مجدداً، وكتم الميكروفون، وتشغيل الردود الصوتية أو إيقافها، وتفعيل التشغيل عند تسجيل الدخول، أو إنهاء البرنامج.

جرّب بعدها مهمة:

```sh
localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"
```

راجع [دليل التثبيت](../install.md) لمعرفة أذونات نظام التشغيل، وملاحظات X11 وWayland، وخيارات برامج التثبيت.

## تحدّث إلى حاسوبك

شغّل `localdive up` مرة واحدة وابدأ الكلام. يبقى localdive جاهزاً في الخلفية ويواصل الاستماع أثناء التفكير والرد والعمل. يمكنك كتمه في أي وقت.

- **يبقى جاهزاً.** تضعه أيقونة صينية النظام أو شريط القوائم في متناولك. فعّل التشغيل عند تسجيل الدخول ليكون جاهزاً بعد كل دخول.
- **يواصل الاستماع.** ما دام الميكروفون مفتوحاً، يعرض شريط عائم كلامك أثناء نطقه ويكتب الرد على الشاشة.
- **تظهر الردود على الشاشة والصوت اختياري.** اقرأ الرد في الشريط أو شغّل مكبر الصوت لسماعه جملة بعد جملة.
- **يمكنك مقاطعته.** تكلّم أثناء حديث localdive أو عمله وسيتوقف. قل "stop" لإلغاء المهمة.
- **يمكنك تصحيحه.** أعطه تعليمة جديدة أثناء المهمة فيترك السابقة ويستخدم تصحيحك كسياق.
- **يمكنك الكتابة أيضاً.** يقبل الحقل نفسه طلباً مكتوباً.

قد تجعل مكبرات الصوت localdive يسمع صوته. تعمل سماعات الرأس بصورة أفضل. اقرأ إعدادات [الجلسات مزدوجة الاتجاه](../duplex.md) و[الصوت](../voice.md).

<table>
  <tr>
    <td width="50%"><img src="../assets/overlay/overlay-light-listening@2x.png" alt="شريط استماع localdive في الوضع الفاتح"></td>
    <td width="50%"><img src="../assets/overlay/overlay-dark-acting@2x.png" alt="شريط تنفيذ localdive ومؤشره في الوضع الداكن"></td>
  </tr>
  <tr>
    <td align="center"><sub>الاستماع في الوضع الفاتح</sub></td>
    <td align="center"><sub>التنفيذ في الوضع الداكن</sub></td>
  </tr>
</table>
<p align="center"><sub>عُرضت باستخدام FakeSession المضمّنة. يتسع الشريط المقيم عند ورود طلب وينكمش إلى مؤشر خمول صغير بين الطلبات.</sub></p>

## ما الذي يفعله؟

- **حلقة القرار** تختار كل إجراء بتمرير أمامي واحد واحتمال. يكتب نموذج اللغة الاختياري الردود والنص المطلوب إدخاله ورسائل الحالة المنطوقة.
- **وضع التنفيذ** ينفّذ المهمة. يمكنه النقر والكتابة والتمرير والسحب وفتح التطبيقات والضغط على المفاتيح.
- **وضع أرني** يشير إلى عنصر التحكم الصحيح، ويرسم حلقة أو إطاراً، ويشرح الخطوة التالية. لا ينقر في هذا الوضع.
- **الصوت** يواصل الاستماع ويعرض النص المنطوق والرد على الشاشة ويتحدث عندما تريد.
- **MCP** يمنح الوكلاء الآخرين أدوات محلية للشاشة والإدخال والصوت.
- **إضافة Hermes Agent** تعرض الأدوات نفسها عبر إضافة أصلية.

أظهر الواجهة التي تعمل باستمرار والإدخال الصوتي والاختصارات العامة باستخدام:

```sh
localdive up
```

اطلب إرشاداً من دون تنفيذ آلي:

```sh
localdive do "Show me where to change the wallpaper" --show
localdive point "the Save button"
```

وجّه طلباً إلى `act` أو `show` أو `answer` أو `ask`:

```sh
localdive run "Show me where to change the wallpaper"
```

اقرأ [نفّذ وأرني](../modes.md) و[الصوت](../voice.md) و[الأمان](../safety.md).

## كيف يعمل

يتكوّن localdive من أربعة مكونات محلية. يمكن تبديل كل مكوّن واستخدام أي مجموعة فرعية منها:

1. **الصوت، اختياري:** يوفر VoxCPM النطق واستنساخ الصوت. يستخدم المسار الأخف عبر sherpa-onnx كلاً من Kokoro أو Piper للنطق وMoonshine للاستماع. ويمكنك الكتابة بدلاً من ذلك.
2. **Deixis، أداة النقر والمؤشر:** يرى الشاشة ويشير إلى الهدف أو ينقر عليه.
3. **نموذج القرار:** يختار كل إجراء. اختر Deem-4B للإنجليزية، أو Karar-4B للتركية، أو Wähler-4B للألمانية، أو نموذج Qwen قياسياً، أو نموذجاً آخر يوفر logprobs.
4. **نموذج اللغة، اختياري:** يكتب الردود المنطوقة أو المعروضة، والنص المطلوب إدخاله، وردود المساعد.

استخدم المكونات الأربعة للحصول على مساعد صوتي يدير حاسوبك، أو شغّل أداة النقر وحدها، أي Deixis مع نموذج قرار، من سطر الأوامر أو عميل MCP أو Hermes.

يلتقط localdive الشاشة لكل إجراء ويقرأ شجرة إمكانية الوصول في نظام التشغيل. يقيّم نموذج القرار قائمة قصيرة من الإجراءات المسماة في تمرير واحد، ويقرأ localdive الاحتمالات من أول token في الرد. عند `act_min_confidence` أو أعلى ينفّذ localdive الإجراء بعد تطبيق سياسة الأمان. تحت هذا الحد يسألك. توفر إطارات عناصر إمكانية الوصول الأهداف، ويعمل Deixis كخيار بصري احتياطي. بعد كل إجراء يتحقق localdive من تغيّر الشاشة قبل القرار التالي.

تبقى حلقة استدعاء أدوات نموذج اللغة الأقدم متاحة عبر `--planner llm`. راجع [النماذج](../models.md) و[البنية](../architecture.md) و[الإعداد](../configuration.md).

## localdive وSkydive

تستخدم هذه المقارنة معلومات الإطلاق المنشورة في 14 ديسمبر 2026. localdive مشروع مستقل وغير تابع لـ OpenAI.

| | localdive | OpenAI Skydive |
|---|---|---|
| المنصات | Windows وmacOS وLinux | تطبيق ChatGPT المكتبي على macOS عند الإطلاق |
| السعر | مجاني، Apache-2.0 | خطط Pro بسعر $100 أو $500 شهرياً؛ مستخدمو Business Premium مؤهلون أيضاً |
| المناطق | بلا حظر إقليمي | يستثني إطلاق Pro المنطقة الاقتصادية الأوروبية والمملكة المتحدة وسويسرا |
| النماذج | يختار نموذج قرار محلي الإجراءات؛ تعالج نماذج اللغة وgrounding الكلمات والأهداف | عائلة OpenAI GPT-6 في السحابة |
| الشاشة والصوت | يبقيان على جهازك عند استخدام endpoints محلية | تُبث صور الشاشة والصوت إلى OpenAI |
| مفتوح المصدر | Apache-2.0 | لا تذكر معلومات الإطلاق المشار إليها إصداراً للشيفرة المصدرية |
| MCP | خادم MCP محلي وإضافة Hermes Agent | لا تذكر معلومات الإطلاق المشار إليها واجهة MCP |

يتخذ المنتجان خيارات مختلفة. راجع [المقارنة الموثقة بالمصادر](../comparison.md) لمعرفة بدائل محلية ومستضافة أخرى.

## النماذج

تختار ملفات التعريف في `src/localdive/models.toml` نموذجاً رئيسياً ونموذج grounding. النموذج الرئيسي هو أيضاً نموذج القرار الافتراضي، لذلك لا تحتاج حلقة القرار إلى تنزيل إضافي. هذه الوسوم هي القيم المضمّنة في الشيفرة.

| ملف التعريف | إرشاد العتاد | النموذج الرئيسي ونموذج القرار الافتراضي | الرؤية |
|---|---|---|---|
| `tiny` | CPU، ‏8 GB RAM | `qwen3.5:2b` | `mertkayacs/deixis-0.8b:q4_k_m` |
| `balanced` | ‏16 GB RAM | `qwen3.5:4b` | `mertkayacs/deixis-4b:q4_k_m` |
| `max` | ‏GPU بسعة 24 GB أو Apple Silicon مع 32 GB RAM | `qwen3.5:27b` | `mertkayacs/deixis-4b:q4_k_m` |
| `hermes` | ‏16 GB RAM | `hermes3:8b` | `mertkayacs/deixis-4b:q4_k_m` |

```sh
localdive models list
localdive models pull balanced
```

يمكنك أيضاً توصيل النموذج الرئيسي ونموذج الرؤية بأي خادم متوافق مع OpenAI. يجب أن يعيد endpoint القرار المخصص logprobs لأول token. راجع [النماذج](../models.md) و[الإعداد](../configuration.md) لإعداد endpoints ونماذج القرار والمحوّلات.

## استخدمه من وكيلك

شغّل MCP من مستودع المصدر بهذا الأمر:

```sh
uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

يمكن للتثبيت الموجود تشغيل `localdive mcp` مباشرة.

### Hermes Agent

أضف هذا الإدخال إلى `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

تتوفر الإضافة الأصلية من نسخة مستنسخة من هذا المستودع:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
```

راجع [دليل Hermes](../hermes.md).

### Claude Desktop

ادمج هذا الإدخال في `claude_desktop_config.json` ثم أعد تشغيل Claude Desktop:

```json
{
  "mcpServers": {
    "localdive": {
      "command": "uvx",
      "args": ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
    }
  }
}
```

### Cursor

أضفه إلى `.cursor/mcp.json` لمشروع واحد أو `~/.cursor/mcp.json` لكل المشاريع:

```json
{
  "mcpServers": {
    "localdive": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
    }
  }
}
```

### Codex

أضفه إلى `~/.codex/config.toml`:

```toml
[mcp_servers.localdive]
command = "uvx"
args = ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

### OpenCode

أضفه إلى `opencode.jsonc`:

```json
{
  "mcp": {
    "servers": {
      "localdive": {
        "type": "local",
        "command": ["uvx", "--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
      }
    }
  }
}
```

اعثر على العملاء الآخرين وإعدادات المزوّدين في [docs/integrations](../integrations/README.md)، أو اقرأ [دليل MCP](../mcp.md).

## الأمان

- يُعامل نص الشاشة كبيانات غير موثوقة ولا يمكنه تفويض مهمة جديدة.
- تتطلب الإجراءات الخطرة تأكيداً إلا إذا استخدمت `--yolo` أو `--allow-risky` صراحة.
- يعرض `--dry-run` الإجراءات المخطط لها من دون إرسال إدخال للفأرة أو لوحة المفاتيح.
- يؤدي الضغط مرتين على Escape أو زر الإيقاف أو Ctrl+C إلى إيقاف المهمة الحالية.
- تُسجّل الإجراءات بصيغة JSONL على جهازك.

## الخصوصية

لا توجد قياسات عن بُعد ولا حساب. عند استخدام endpoints محلية تبقى لقطات الشاشة والصوت وprompts النماذج على حاسوبك. يعالج نموذج الكلام المحلي صوت الميكروفون على جهازك. يحتاج التثبيت وتنزيل النماذج أول مرة إلى اتصال بالشبكة. يغيّر اختيار endpoint بعيد هذا الحد، كما توضّح صفحة [الإعداد](../configuration.md). يتلقى عملاء MCP نتائج الأدوات، لذلك يملك الوكيل المستضاف مسار بيانات خاصاً به للقطات الشاشة والنصوص المنطوقة.

## التوثيق

- [التثبيت](../install.md)
- [النماذج](../models.md)
- [الصوت](../voice.md)
- [الجلسات مزدوجة الاتجاه](../duplex.md)
- [نفّذ وأرني](../modes.md)
- [الإعداد](../configuration.md)
- [MCP](../mcp.md) و[Hermes Agent](../hermes.md)
- [الأمان](../safety.md)
- [استكشاف الأخطاء](../troubleshooting.md)
- [المقارنة](../comparison.md)
- [البنية](../architecture.md)
- [الأسئلة الشائعة](../faq.md)
- [ترجمات README](README.md)

## خريطة الطريق

راجع [ROADMAP.md](../../ROADMAP.md) للأعمال المخطط لها والقيود الحالية للمنصات.

## المساهمة

اقرأ [CONTRIBUTING.md](../../CONTRIBUTING.md)، وتصفّح [المشكلات المناسبة للمساهمة الأولى](https://github.com/EschatiaLabs/localdive/labels/good%20first%20issue)، أو انضم إلى [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions). نرحب بأسئلة الإعداد ونتائج العتاد وتصحيحات التوثيق.

## الأسئلة الشائعة

### هل يوجد بديل مجاني لـ Skydive؟

localdive مجاني ومرخّص وفق Apache-2.0. يستخدم نماذج على عتادك من دون اشتراك أو حساب. تبقى تكاليف العتاد والطاقة وشروط النماذج المنفصلة سارية.

### هل يعمل على Windows؟

نعم. تطبيقات Windows العادية مدعومة. للتحكم في تطبيق يعمل بصلاحيات مرتفعة، يجب تشغيل localdive في نافذة مرتفعة الصلاحيات أيضاً. يشرح [دليل التثبيت](../install.md) حدود الأذونات.

### هل يستمع طوال الوقت؟

يبدأ localdive مرة واحدة ويبقى جاهزاً في الخلفية. عندما يكون الصوت مفعّلاً والميكروفون غير مكتوم، يبقى مفتوحاً لتتحدث من دون اختصار. اكتمه من صينية النظام أو باختصار الكتم، أو انتقل إلى وضع اضغط للتحدث، أو أوقف الاستماع. عند استخدام endpoints محلية يعالج نموذج الكلام الصوت على جهازك.

### ما النماذج التي يحتاج إليها؟

تستخدم ملفات التعريف الافتراضية Qwen أو Hermes كنموذج رئيسي ونموذج قرار افتراضي، وDeixis عبر Ollama للرؤية. يعيد نموذج القرار استخدام النموذج الرئيسي، لذلك لا يلزم تنزيل إضافي. يستخدم الصوت نماذج sherpa-onnx. ويمكنك إعداد نموذج آخر يُقدّم عبر endpoint متوافق مع OpenAI.

### هل تغادر أي بيانات حاسوبي؟

عند استخدام endpoints محلية تبقى صور الشاشة والصوت وprompts على حاسوبك. لا يتضمن localdive قياسات عن بُعد ولا يحتاج إلى حساب. تستخدم برامج التثبيت وتنزيلات النماذج الأولى الشبكة. تحتفظ التطبيقات التي يفتحها localdive بسلوكها الشبكي الخاص. يتلقى عملاء MCP نتائج الأدوات وقد يرسلها العميل المستضاف إلى مزوّده.

### هل يستطيع Claude أو Hermes استخدامه؟

نعم. يمكن لـ Claude Desktop وClaude Code وHermes Agent الاتصال عبر MCP. لدى Hermes Agent أيضاً إضافة أصلية تضم 12 أداة. راجع [MCP](../mcp.md) و[Hermes](../hermes.md).

### كيف يختلف عن Clicky؟

يصف مستودع Clicky مفتوح المصدر مساعداً ومدرّباً لنظام macOS تستخدم سلسلة المعالجة الموثقة فيه خدمات خارجية. يشغّل localdive سلسلة نماذجه محلياً، ويدعم Windows وmacOS وLinux، ويقدم وضعي التنفيذ وأرني، ويعرض أدوات MCP وHermes. تتعلق هذه المقارنة بمستودع Clicky لا بخدمة HeyClicky المنفصلة.

### هل يعمل Linux مع Wayland؟

يحظى X11 بدعم كامل. على Wayland استخدم جلسة X11 أو XWayland وشغّل `localdive doctor`. توجد backends أصلية للبوابة وydotool ضمن [خريطة الطريق](../../ROADMAP.md).

## سجل النجوم

[![مخطط سجل النجوم](https://api.star-history.com/svg?repos=EschatiaLabs/localdive&type=Date)](https://star-history.com/#EschatiaLabs/localdive&Date)

## المساهمون

[![المساهمون](https://contrib.rocks/image?repo=EschatiaLabs/localdive)](https://github.com/EschatiaLabs/localdive/graphs/contributors)

إذا كان localdive مفيداً لك فأضف نجمة إلى المستودع لتجده لاحقاً وتساعد الآخرين على اكتشافه.

## مبني على

يستخدم localdive كلاً من [mss](https://github.com/BoboTiG/python-mss)، و[pynput](https://github.com/moses-palmer/pynput)، و[Pillow](https://python-pillow.org/)، و[httpx](https://www.python-httpx.org/)، و[Typer](https://typer.tiangolo.com/)، و[platformdirs](https://platformdirs.readthedocs.io/)، و[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)، و[NumPy](https://numpy.org/)، و[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)، و[sounddevice](https://python-sounddevice.readthedocs.io/)، و[PySide6](https://www.qt.io/qt-for-python)، و[pyobjc](https://pyobjc.readthedocs.io/)، و[UI Automation for Windows](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows)، و[Ollama](https://ollama.com/)، و[uv](https://docs.astral.sh/uv/).

## الرخصة

Apache-2.0. لأوزان النماذج وموارد الصوت رخصها الخاصة، وهي مدرجة مع مصادرها في سجل النماذج.

صنعته [Eschatia Labs](https://eschatialabs.com).

</div>

---

<sub>هل أعجبك هذا المشروع؟ [كن راعيًا](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive) واعرض شركتك أو منتجك هنا.</sub>
