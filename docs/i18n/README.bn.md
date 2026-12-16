<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../brand/png/localdive-banner-dark.png">
    <img src="../brand/png/localdive-banner.png" alt="localdive: আপনার কম্পিউটারের সঙ্গে কথা বলুন। এটি শোনে, উত্তর দেয় এবং কাজটি সম্পন্ন করে।" width="1280">
  </picture>
</p>

<h1 align="center">localdive</h1>

<p align="center"><strong>OpenAI Skydive-এর সম্পূর্ণ লোকাল, ফ্রি ও ওপেন সোর্স বিকল্প।</strong></p>

<p align="center">আপনার কম্পিউটারের সঙ্গে কথা বলুন। নিজের মেশিনে চলা স্থানীয় মডেল দিয়ে এটি শোনে, উত্তর দেয় এবং কাজটি সম্পন্ন করে।</p>

<!-- mcp-name: io.github.EschatiaLabs/localdive -->
<p align="center">
  <a href="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml"><img src="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.apache.org/licenses/LICENSE-2.0"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="লাইসেন্স"></a>
  <img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776ab" alt="Python 3.11, 3.12 এবং 3.13">
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows%20%7C%20Linux-176b58" alt="macOS, Windows এবং Linux">
  <a href="https://www.npmjs.com/package/localdive"><img src="https://img.shields.io/npm/v/localdive?label=npm" alt="npm সংস্করণ"></a>
  <a href="https://github.com/EschatiaLabs/localdive/stargazers"><img src="https://img.shields.io/github/stars/EschatiaLabs/localdive?style=flat" alt="স্টার"></a>
  <a href="https://github.com/EschatiaLabs/localdive/discussions"><img src="https://img.shields.io/badge/GitHub-Discussions-blue" alt="আলোচনা"></a>
  <a href="https://localdive.mertkayacs.com"><img src="https://img.shields.io/badge/site-localdive.mertkayacs.com-176b58" alt="ওয়েবসাইট"></a>
</p>

<p align="center">
  <a href="../../README.md">English</a>&nbsp;&nbsp;
  <a href="README.tr.md">Türkçe</a>&nbsp;&nbsp;
  <a href="README.de.md">Deutsch</a>&nbsp;&nbsp;
  <a href="README.es.md">Español</a>&nbsp;&nbsp;
  <a href="README.fr.md">Français</a>&nbsp;&nbsp;
  <a href="README.pt-BR.md">Português (Brasil)</a>&nbsp;&nbsp;
  <a href="README.ar.md">العربية</a>&nbsp;&nbsp;
  <a href="README.sw.md">Kiswahili</a>&nbsp;&nbsp;
  <a href="README.hi.md">हिन्दी</a>&nbsp;&nbsp;
  <a href="README.bn.md"><strong>বাংলা</strong></a>&nbsp;&nbsp;
  <a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;
  <a href="README.ja.md">日本語</a>&nbsp;&nbsp;
  <a href="README.ko.md">한국어</a>&nbsp;&nbsp;
  <a href="README.md"><strong>সব ভাষা</strong></a>
</p>

<p align="center"><sub>Translated from English. Corrections welcome.</sub></p>

<p align="center">
  <a href="#দ্রুত-শুরু">ইনস্টল</a>&nbsp;&nbsp;
  <a href="#demo">ডেমো</a>&nbsp;&nbsp;
  <a href="../duplex.md">ডুপ্লেক্স ভয়েস</a>&nbsp;&nbsp;
  <a href="#কীভাবে-কাজ-করে">কীভাবে কাজ করে</a>&nbsp;&nbsp;
  <a href="#মডেল">মডেল</a>&nbsp;&nbsp;
  <a href="../modes.md">মোড</a>&nbsp;&nbsp;
  <a href="#সাধারণ-প্রশ্ন">FAQ</a>&nbsp;&nbsp;
  <a href="../../CONTRIBUTING.md">অবদান</a>
</p>

> আমাদের পাশে দাঁড়াতে চান? স্পনসরশিপ সংক্রান্ত যোগাযোগ: **[founders@eschatialabs.com](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive)**। আমরা GPU স্পনসরশিপও গ্রহণ করি।

<a id="demo"></a>

## ডেমো

<p align="center">
  <a href="https://localdive.mertkayacs.com/">
    <img src="https://raw.githubusercontent.com/EschatiaLabs/localdive/media/demo/v2/bn.webp" alt="localdive-এর আসল ইন্টারফেসে উত্তর থামানো, থিম বদলানো, অনুরোধ টাইপ করা এবং মিউট করার ডেমো" width="1200">
  </a>
</p>
<p align="center"><sub>আসল ইন্টারফেস, পূর্বনির্ধারিত সেশন। <a href="https://localdive.mertkayacs.com/">বর্ণনাসহ ডেমো দেখুন।</a></sub></p>

## দ্রুত শুরু

ডিফল্ট মডেল প্রোফাইলের জন্য [Ollama](https://ollama.com) 0.12.11 বা নতুন সংস্করণ ইনস্টল করে চালু করুন। সিদ্ধান্ত মডেল প্রথম token-এর logprobs পড়ে। এরপর localdive ইনস্টল করুন।

যেকোনো অপারেটিং সিস্টেমে শুরু করার সবচেয়ে সহজ উপায় npm। এর জন্য [Node.js](https://nodejs.org) 18 বা নতুন এবং `PATH`-এ [uv](https://docs.astral.sh/uv/getting-started/installation/) বা pipx দরকার:

```sh
npx localdive
```

`localdive` কমান্ডটি স্থায়ীভাবে রাখতে সিস্টেমজুড়ে ইনস্টল করুন:

```sh
npm install -g localdive
```

`npx localdive` ও `npm install -g localdive`-এর জন্য localdive-এর npm রিলিজ দরকার। সেটি প্রকাশিত না হওয়া পর্যন্ত নিচের Homebrew, Scoop, uv বা pipx কমান্ড ব্যবহার করুন।

### macOS

```sh
brew install eschatialabs/tap/localdive
```

Node.js থাকলে এর বদলে `npx localdive` বা `npm install -g localdive` চালাতে পারেন।

### Windows

```powershell
scoop bucket add eschatialabs https://github.com/EschatiaLabs/scoop-bucket
scoop install localdive
```

Node.js থাকলে এর বদলে `npx localdive` বা `npm install -g localdive` চালাতে পারেন।

### Linux

```sh
brew install eschatialabs/tap/localdive
```

Node.js থাকলে এর বদলে `npx localdive` বা `npm install -g localdive` চালাতে পারেন।

Debian বা Ubuntu-তে অডিও ও Qt লাইব্রেরি না থাকলে ইনস্টল করুন:

```sh
sudo apt install libportaudio2 libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0
```

X11 সেশন ব্যবহার করুন। Wayland-এ এই রিলিজে ইনপুট ও স্ক্রিন ক্যাপচারে সীমাবদ্ধতা আছে।

### যেকোনো অপারেটিং সিস্টেম (npm, pnpm, Bun)

এর জন্য Node.js 18 বা নতুন সংস্করণ এবং `PATH`-এ uv অথবা pipx থাকতে হবে। দুটিই না থাকলে লঞ্চার uv-এর ইনস্টলেশন পেজের লিংক দেখায়।

npm দিয়ে একবার চালান অথবা সিস্টেমজুড়ে ইনস্টল করুন:

```sh
npx localdive
npm install -g localdive
```

pnpm দিয়ে একবার চালান অথবা সিস্টেমজুড়ে ইনস্টল করুন:

```sh
pnpm dlx localdive
pnpm add -g localdive
```

Bun দিয়ে:

```sh
bunx localdive
```

### সোর্স থেকে

uv দিয়ে:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

pipx দিয়ে:

```sh
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

প্রস্তাবিত প্রোফাইল দেখুন এবং মডেল ডাউনলোড অনুমোদন করুন:

```sh
localdive setup
```

সহকারী একবার চালু করুন:

```sh
localdive up
```

ট্রে বা মেনু বার থেকে লগইনে চালু হওয়া সক্রিয় করুন, অথবা এই কমান্ড চালান:

```sh
localdive autostart enable
```

Skydive-এর মতো এটি ব্যাকগ্রাউন্ডে চলতে এবং শুনতে থাকে। বার বন্ধ করলে শুধু লুকিয়ে যায়। ট্রে বা মেনু বার আইকন থেকে আবার দেখান, মাইক্রোফোন মিউট করুন, ভয়েস উত্তর চালু বা বন্ধ করুন, লগইনে চালু হওয়া সক্রিয় করুন বা অ্যাপ থেকে বেরিয়ে যান।

এরপর একটি কাজ চেষ্টা করুন:

```sh
localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"
```

অপারেটিং সিস্টেমের অনুমতি, X11 ও Wayland-এর তথ্য এবং ইনস্টলার বিকল্পের জন্য [ইনস্টলেশন গাইড](../install.md) পড়ুন।

## আপনার কম্পিউটারের সঙ্গে কথা বলুন

`localdive up` একবার চালিয়ে কথা বলুন। localdive ব্যাকগ্রাউন্ডে প্রস্তুত থাকে এবং ভাবা, উত্তর দেওয়া ও কাজ করার সময়ও শুনতে থাকে। যেকোনো সময় মিউট করতে পারেন।

- **প্রস্তুত থাকে।** ট্রে বা মেনু বার আইকন localdive-কে হাতের কাছে রাখে। প্রতিবার লগইনের পর প্রস্তুত রাখতে লগইনে চালু করুন বিকল্পটি সক্রিয় করুন।
- **শুনতে থাকে।** মাইক্রোফোন খোলা থাকলে ভাসমান বার আপনার কথা তাৎক্ষণিক দেখায় এবং উত্তর স্ক্রিনে লেখে।
- **উত্তর স্ক্রিনে দেখা যায়, কণ্ঠ ঐচ্ছিক।** বারে উত্তর পড়ুন বা স্পিকার চালু করে বাক্য ধরে শুনুন।
- **মাঝপথে থামাতে পারেন।** localdive কথা বলা বা কাজ করার সময় কথা বলুন, এটি থামবে। কাজ বাতিল করতে "stop" বলুন।
- **সংশোধন করতে পারেন।** কাজ চলার সময় নতুন নির্দেশ দিন। এটি আগের কাজ ছেড়ে আপনার সংশোধনকে প্রসঙ্গ হিসেবে নেবে।
- **টাইপও করতে পারেন।** একই ঘর লিখিত অনুরোধ নেয়।

স্পিকার ব্যবহার করলে localdive নিজের কণ্ঠ শুনতে পারে। হেডফোনে ভালো ফল পাওয়া যায়। সেটিং জানতে [ডুপ্লেক্স সেশন](../duplex.md) ও [ভয়েস](../voice.md) নথি পড়ুন।

<table>
  <tr>
    <td width="50%"><img src="../assets/overlay/overlay-light-listening@2x.png" alt="লাইট মোডে localdive-এর শোনার বার"></td>
    <td width="50%"><img src="../assets/overlay/overlay-dark-acting@2x.png" alt="ডার্ক মোডে localdive-এর কাজের বার ও পয়েন্টার"></td>
  </tr>
  <tr>
    <td align="center"><sub>লাইট মোডে শোনা</sub></td>
    <td align="center"><sub>ডার্ক মোডে কাজ</sub></td>
  </tr>
</table>
<p align="center"><sub>অন্তর্ভুক্ত FakeSession দিয়ে রেন্ডার করা হয়েছে। স্থায়ী বার অনুরোধ এলে প্রসারিত হয় এবং অনুরোধের মাঝে ছোট নিষ্ক্রিয় নির্দেশকে সংকুচিত হয়।</sub></p>

## এটি যা করে

- **সিদ্ধান্ত লুপ** একটি forward pass ও সম্ভাবনা দিয়ে প্রতিটি কাজ বেছে নেয়। ঐচ্ছিক ভাষা মডেল উত্তর, টাইপ করার লেখা এবং কথ্য স্ট্যাটাস লেখে।
- **Do মোড** কাজটি সম্পন্ন করে। এটি ক্লিক, টাইপ, স্ক্রল, ড্র্যাগ, অ্যাপ খোলা এবং কী চাপতে পারে।
- **Show me মোড** সঠিক নিয়ন্ত্রণ দেখায়, বৃত্ত বা বাক্স আঁকে এবং পরের ধাপ বোঝায়। এই মোডে ক্লিক করে না।
- **ভয়েস** শুনতে থাকে, ট্রান্সক্রিপ্ট ও উত্তর স্ক্রিনে দেখায় এবং চাইলে কথা বলে।
- **MCP** অন্য এজেন্টকে স্থানীয় স্ক্রিন, ইনপুট ও ভয়েস টুল দেয়।
- **Hermes Agent প্লাগইন** একই টুল নেটিভ প্লাগইনের মাধ্যমে দেয়।

দীর্ঘমেয়াদি ওভারলে, ভয়েস ইনপুট ও গ্লোবাল হটকি দেখাতে:

```sh
localdive up
```

অটোমেশন ছাড়া নির্দেশনা চান:

```sh
localdive do "Show me where to change the wallpaper" --show
localdive point "the Save button"
```

অনুরোধ `act`, `show`, `answer` বা `ask`-এ পাঠান:

```sh
localdive run "Show me where to change the wallpaper"
```

[Do ও Show me](../modes.md), [ভয়েস](../voice.md) এবং [নিরাপত্তা](../safety.md) পড়ুন।

## কীভাবে কাজ করে

localdive-এর চারটি স্থানীয় অংশ আছে। প্রতিটি বদলানো যায় এবং যেকোনো অংশের সমন্বয় ব্যবহার করা যায়:

1. **ভয়েস, ঐচ্ছিক:** VoxCPM কথা ও কণ্ঠ ক্লোনিং দেয়। হালকা sherpa-onnx পথে কথা বলার জন্য Kokoro বা Piper এবং শোনার জন্য Moonshine ব্যবহৃত হয়। চাইলে টাইপ করতে পারেন।
2. **Deixis, ক্লিকার ও পয়েন্টার:** স্ক্রিন দেখে এবং লক্ষ্য দেখায় বা ক্লিক করে।
3. **সিদ্ধান্ত মডেল:** প্রতিটি কাজ বেছে নেয়। ইংরেজির জন্য Deem-4B, তুর্কির জন্য Karar-4B, জার্মানের জন্য Wähler-4B, সাধারণ Qwen মডেল বা logprobs দেওয়া অন্য মডেল বেছে নিন।
4. **ভাষা মডেল, ঐচ্ছিক:** কথ্য বা লিখিত উত্তর, টাইপ করার লেখা এবং সহকারীর উত্তর লেখে।

চারটি অংশ একসঙ্গে ব্যবহার করে কম্পিউটার চালানো ভয়েস সহকারী তৈরি করুন, অথবা শুধু ক্লিকার, অর্থাৎ Deixis ও সিদ্ধান্ত মডেল, CLI, MCP ক্লায়েন্ট বা Hermes থেকে চালান।

প্রতিটি কাজের জন্য localdive স্ক্রিন ক্যাপচার করে এবং অপারেটিং সিস্টেমের accessibility tree পড়ে। সিদ্ধান্ত মডেল একবারে লেবেল দেওয়া অল্প কয়েকটি কাজ স্কোর করে, আর localdive প্রথম উত্তর token থেকে সম্ভাবনা পড়ে। `act_min_confidence` বা তার বেশি হলে নিরাপত্তা নীতি প্রয়োগের পর localdive কাজটি করে। এর নিচে হলে জিজ্ঞেস করে। accessibility element box লক্ষ্য দেয় এবং Deixis ভিজ্যুয়াল বিকল্প হিসেবে কাজ করে। প্রতিটি কাজের পর পরের সিদ্ধান্তের আগে localdive স্ক্রিন বদলেছে কি না দেখে।

পুরোনো ভাষা মডেল tool-call লুপ `--planner llm` দিয়ে ব্যবহার করা যায়। [মডেল](../models.md), [আর্কিটেকচার](../architecture.md) এবং [কনফিগারেশন](../configuration.md) দেখুন।

## localdive ও Skydive

এই তুলনা 14 ডিসেম্বর 2026-এ প্রকাশিত লঞ্চ তথ্য ব্যবহার করে। localdive স্বাধীন প্রকল্প এবং OpenAI-এর সঙ্গে যুক্ত নয়।

| | localdive | OpenAI Skydive |
|---|---|---|
| প্ল্যাটফর্ম | Windows, macOS, Linux | লঞ্চের সময় macOS-এর ChatGPT ডেস্কটপ অ্যাপ |
| দাম | বিনামূল্যে, Apache-2.0 | মাসে $100 বা $500-এর Pro প্ল্যান; Business Premium ব্যবহারকারীরাও যোগ্য |
| অঞ্চল | কোনো অঞ্চলভিত্তিক বাধা নেই | লঞ্চের সময় Pro চালু হয়নি EEA, UK ও Switzerland-এ |
| মডেল | স্থানীয় সিদ্ধান্ত মডেল কাজ বেছে নেয়; ভাষা ও grounding মডেল শব্দ ও লক্ষ্য সামলায় | ক্লাউডে OpenAI GPT-6 পরিবার |
| স্ক্রিন ও অডিও | স্থানীয় endpoints ব্যবহার করলে আপনার মেশিনে থাকে | স্ক্রিন ইমেজ ও অডিও OpenAI-তে স্ট্রিম হয় |
| ওপেন সোর্স | Apache-2.0 | উদ্ধৃত লঞ্চ তথ্যে সোর্স রিলিজ উল্লেখ নেই |
| MCP | স্থানীয় MCP সার্ভার ও Hermes Agent প্লাগইন | উদ্ধৃত লঞ্চ তথ্যে MCP ইন্টারফেস উল্লেখ নেই |

দুটি পণ্য আলাদা সিদ্ধান্ত নেয়। অন্য স্থানীয় ও হোস্ট করা বিকল্পের জন্য [উৎসসহ তুলনা](../comparison.md) দেখুন।

## মডেল

`src/localdive/models.toml`-এর প্রোফাইল প্রধান মডেল ও grounding মডেল বেছে নেয়। প্রধান মডেলই ডিফল্ট সিদ্ধান্ত মডেল, তাই সিদ্ধান্ত লুপে আলাদা ডাউনলোড লাগে না। এই ট্যাগগুলো কোডে দেওয়া মান।

| প্রোফাইল | হার্ডওয়্যার নির্দেশনা | প্রধান ও ডিফল্ট সিদ্ধান্ত মডেল | ভিশন |
|---|---|---|---|
| `tiny` | CPU, 8 GB RAM | `qwen3.5:2b` | `mertkayacs/deixis-0.8b:q4_k_m` |
| `balanced` | 16 GB RAM | `qwen3.5:4b` | `mertkayacs/deixis-4b:q4_k_m` |
| `max` | 24 GB GPU বা 32 GB RAM-সহ Apple Silicon | `qwen3.5:27b` | `mertkayacs/deixis-4b:q4_k_m` |
| `hermes` | 16 GB RAM | `hermes3:8b` | `mertkayacs/deixis-4b:q4_k_m` |

```sh
localdive models list
localdive models pull balanced
```

প্রধান ও ভিশন মডেল যেকোনো OpenAI-compatible সার্ভারে সংযোগ করতে পারে। কাস্টম সিদ্ধান্ত endpoint-কে প্রথম token-এর logprobs ফেরত দিতে হবে। endpoint, সিদ্ধান্ত মডেল ও অ্যাডাপ্টারের সেটিংয়ের জন্য [মডেল](../models.md) ও [কনফিগারেশন](../configuration.md) দেখুন।

## আপনার এজেন্ট থেকে ব্যবহার করুন

সোর্স রিপোজিটরি থেকে এই কমান্ডে MCP চালু করুন:

```sh
uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

আগে থেকে ইনস্টল থাকলে সরাসরি `localdive mcp` চালানো যায়।

### Hermes Agent

এই এন্ট্রি `~/.hermes/config.yaml`-এ যোগ করুন:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

এই রিপোজিটরির ক্লোন থেকে নেটিভ প্লাগইন পাওয়া যায়:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
```

[Hermes গাইড](../hermes.md) দেখুন।

### Claude Desktop

এই এন্ট্রি `claude_desktop_config.json`-এ মিশিয়ে Claude Desktop পুনরায় চালু করুন:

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

একটি প্রকল্পের জন্য `.cursor/mcp.json` বা সব প্রকল্পের জন্য `~/.cursor/mcp.json`-এ যোগ করুন:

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

`~/.codex/config.toml`-এ যোগ করুন:

```toml
[mcp_servers.localdive]
command = "uvx"
args = ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

### OpenCode

`opencode.jsonc`-এ যোগ করুন:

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

অন্য ক্লায়েন্ট ও provider preset [docs/integrations](../integrations/README.md)-এ পাবেন, অথবা [MCP গাইড](../mcp.md) পড়ুন।

## নিরাপত্তা

- স্ক্রিনের লেখা অবিশ্বস্ত ডেটা হিসেবে ধরা হয় এবং নতুন কাজ অনুমোদন করতে পারে না।
- ঝুঁকিপূর্ণ কাজে নিশ্চিতকরণ লাগে, যদি না আপনি স্পষ্টভাবে `--yolo` বা `--allow-risky` ব্যবহার করেন।
- `--dry-run` মাউস বা কিবোর্ড ইনপুট না পাঠিয়ে পরিকল্পিত কাজ দেখায়।
- Escape দুবার, Stop বোতাম বা Ctrl+C বর্তমান কাজ থামায়।
- কাজগুলো আপনার মেশিনে JSONL হিসেবে লেখা হয়।

## গোপনীয়তা

কোনো টেলিমেট্রি বা অ্যাকাউন্ট নেই। স্থানীয় endpoints ব্যবহার করলে স্ক্রিনশট, অডিও ও মডেল prompts আপনার কম্পিউটারে থাকে। স্থানীয় স্পিচ মডেল মাইক্রোফোন অডিও আপনার মেশিনেই প্রক্রিয়া করে। ইনস্টলেশন ও প্রথমবার মডেল ডাউনলোডে নেটওয়ার্ক লাগে। দূরের মডেল endpoint বেছে নিলে এই সীমা বদলায়, যা [কনফিগারেশন](../configuration.md)-এ লেখা আছে। MCP ক্লায়েন্ট টুলের ফল পায়, তাই হোস্ট করা এজেন্টের স্ক্রিনশট ও ট্রান্সক্রিপ্টের জন্য নিজস্ব ডেটা পথ থাকে।

## নথি

- [ইনস্টলেশন](../install.md)
- [মডেল](../models.md)
- [ভয়েস](../voice.md)
- [ডুপ্লেক্স সেশন](../duplex.md)
- [Do ও Show me](../modes.md)
- [কনফিগারেশন](../configuration.md)
- [MCP](../mcp.md) এবং [Hermes Agent](../hermes.md)
- [নিরাপত্তা](../safety.md)
- [সমস্যা সমাধান](../troubleshooting.md)
- [তুলনা](../comparison.md)
- [আর্কিটেকচার](../architecture.md)
- [FAQ](../faq.md)
- [README অনুবাদ](README.md)

## রোডম্যাপ

পরিকল্পিত কাজ ও বর্তমান প্ল্যাটফর্ম সীমার জন্য [ROADMAP.md](../../ROADMAP.md) দেখুন।

## অবদান

[CONTRIBUTING.md](../../CONTRIBUTING.md) পড়ুন, [good first issues](https://github.com/EschatiaLabs/localdive/labels/good%20first%20issue) দেখুন বা [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions)-এ যোগ দিন। সেটআপ প্রশ্ন, হার্ডওয়্যার ফলাফল ও নথি সংশোধন স্বাগত।

## সাধারণ প্রশ্ন

### Skydive-এর বিনামূল্যের বিকল্প আছে কি?

localdive বিনামূল্যের এবং Apache-2.0 লাইসেন্সপ্রাপ্ত। এটি সাবস্ক্রিপশন বা অ্যাকাউন্ট ছাড়াই আপনার হার্ডওয়্যারে মডেল চালায়। হার্ডওয়্যার, বিদ্যুৎ এবং পৃথক মডেলের শর্ত প্রযোজ্য থাকে।

### Windows-এ চলে কি?

হ্যাঁ। সাধারণ Windows অ্যাপ সমর্থিত। উঁচু অনুমতিতে চলা অ্যাপ নিয়ন্ত্রণ করতে localdive-কেও উঁচু অনুমতির উইন্ডোতে চালাতে হবে। [ইনস্টলেশন গাইড](../install.md) এই অনুমতির সীমা বোঝায়।

### সব সময় শোনে কি?

localdive একবার চালু হয়ে ব্যাকগ্রাউন্ডে প্রস্তুত থাকে। ভয়েস চালু এবং মাইক্রোফোন আনমিউট থাকলে হটকি ছাড়া কথা বলার জন্য এটি খোলা থাকে। ট্রে বা মিউট হটকি থেকে মিউট করুন, push-to-talk-এ যান বা শোনা বন্ধ করুন। স্থানীয় endpoints-এ স্পিচ মডেল অডিও আপনার মেশিনে প্রক্রিয়া করে।

### কোন মডেল দরকার?

ডিফল্ট প্রোফাইল প্রধান ও সিদ্ধান্ত মডেল হিসেবে Qwen বা Hermes এবং Ollama দিয়ে ভিশনের জন্য Deixis ব্যবহার করে। সিদ্ধান্ত মডেল প্রধান মডেলই আবার ব্যবহার করে, তাই অতিরিক্ত ডাউনলোড লাগে না। ভয়েস sherpa-onnx মডেল ব্যবহার করে। OpenAI-compatible endpoint থেকে দেওয়া অন্য মডেলও কনফিগার করা যায়।

### আমার কম্পিউটার থেকে কোনো ডেটা বের হয় কি?

স্থানীয় endpoints ব্যবহার করলে স্ক্রিন ইমেজ, অডিও ও prompts আপনার কম্পিউটারে থাকে। localdive-এ টেলিমেট্রি নেই এবং অ্যাকাউন্ট লাগে না। ইনস্টলার ও প্রথম মডেল ডাউনলোড নেটওয়ার্ক ব্যবহার করে। localdive যে অ্যাপ খোলে তাদের নিজস্ব নেটওয়ার্ক আচরণ থাকে। MCP ক্লায়েন্ট টুলের ফল পায় এবং হোস্ট করা ক্লায়েন্ট তা নিজের provider-কে পাঠাতে পারে।

### Claude বা Hermes কি এটি ব্যবহার করতে পারে?

হ্যাঁ। Claude Desktop, Claude Code এবং Hermes Agent MCP দিয়ে যুক্ত হতে পারে। Hermes Agent-এর 12টি টুলসহ নেটিভ প্লাগইনও আছে। [MCP](../mcp.md) ও [Hermes](../hermes.md) দেখুন।

### Clicky থেকে কীভাবে আলাদা?

ওপেন সোর্স Clicky রিপোজিটরি macOS-এর একটি সহকারী ও শিক্ষক বর্ণনা করে, যার নথিভুক্ত পাইপলাইন বাইরের সেবা ব্যবহার করে। localdive নিজের মডেল পাইপলাইন স্থানীয়ভাবে চালায়, Windows, macOS ও Linux সমর্থন করে, Do ও Show me মোড দেয় এবং MCP ও Hermes টুল প্রকাশ করে। এই তুলনা Clicky রিপোজিটরির সঙ্গে, আলাদা HeyClicky সেবার সঙ্গে নয়।

### Linux কি Wayland-এ কাজ করে?

X11 সম্পূর্ণ সমর্থিত। Wayland-এ X11 session বা XWayland ব্যবহার করুন এবং `localdive doctor` চালান। নেটিভ portal ও ydotool backend [রোডম্যাপ](../../ROADMAP.md)-এ আছে।

## স্টার ইতিহাস

[![স্টার ইতিহাস চার্ট](https://api.star-history.com/svg?repos=EschatiaLabs/localdive&type=Date)](https://star-history.com/#EschatiaLabs/localdive&Date)

## অবদানকারীরা

[![অবদানকারী](https://contrib.rocks/image?repo=EschatiaLabs/localdive)](https://github.com/EschatiaLabs/localdive/graphs/contributors)

localdive কাজে লাগলে রিপোজিটরিতে স্টার দিন, যাতে পরে খুঁজে পান এবং অন্যরা আবিষ্কার করতে পারে।

## যেসব প্রকল্পের ওপর তৈরি

localdive [mss](https://github.com/BoboTiG/python-mss), [pynput](https://github.com/moses-palmer/pynput), [Pillow](https://python-pillow.org/), [httpx](https://www.python-httpx.org/), [Typer](https://typer.tiangolo.com/), [platformdirs](https://platformdirs.readthedocs.io/), [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [NumPy](https://numpy.org/), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), [sounddevice](https://python-sounddevice.readthedocs.io/), [PySide6](https://www.qt.io/qt-for-python), [pyobjc](https://pyobjc.readthedocs.io/), [UI Automation for Windows](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows), [Ollama](https://ollama.com/) এবং [uv](https://docs.astral.sh/uv/) ব্যবহার করে।

## লাইসেন্স

Apache-2.0. মডেল weight ও ভয়েস asset-এর নিজস্ব লাইসেন্স আছে, যা উৎসসহ মডেল রেজিস্ট্রিতে দেওয়া।

[Eschatia Labs](https://eschatialabs.com) নির্মিত।

---

<sub>প্রকল্পটি ভালো লেগেছে? [স্পনসর হোন](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive) এবং আপনার প্রতিষ্ঠান বা পণ্য এখানে দেখান।</sub>
