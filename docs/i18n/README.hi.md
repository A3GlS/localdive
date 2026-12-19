<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../brand/svg/localdive-logo-on-dark.svg">
    <img src="../brand/svg/localdive-logo-on-light.svg" alt="localdive" width="260">
  </picture>
</p>

<h1 align="center">अपने कंप्यूटर से बात करें। यह काम पूरा करता है।</h1>

<p align="center">
  <b>OpenAI Skydive का पूरी तरह स्थानीय, मुफ़्त और ओपन सोर्स विकल्प।</b><br>
  आपकी मशीन पर चलने वाले स्थानीय मॉडल सुनते हैं, जवाब देते हैं और काम पूरा करते हैं।
</p>

<!-- mcp-name: io.github.EschatiaLabs/localdive -->

<p align="center">
  <a href="https://www.npmjs.com/package/localdive"><img alt="npm संस्करण" src="https://img.shields.io/npm/v/localdive?style=flat-square&logo=npm&label=npm&color=176B58"></a>
  <a href="../../LICENSE"><img alt="लाइसेंस" src="https://img.shields.io/badge/license-Apache--2.0-14231E?style=flat-square"></a>
  <a href="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/EschatiaLabs/localdive/ci.yml?branch=main&style=flat-square&label=CI"></a>
  <img alt="macOS, Windows और Linux" src="https://img.shields.io/badge/macOS%20%7C%20Windows%20%7C%20Linux-14231E?style=flat-square">
  <img alt="Python 3.11, 3.12 और 3.13" src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-14231E?style=flat-square">
  <a href="https://github.com/EschatiaLabs/localdive"><img alt="स्टार" src="https://img.shields.io/github/stars/EschatiaLabs/localdive?style=flat-square&logo=github&color=8A6D3B"></a>
  <a href="https://github.com/EschatiaLabs/localdive/discussions"><img alt="चर्चाएँ" src="https://img.shields.io/badge/Discussions-14231E?style=flat-square"></a>
</p>

<p align="center">
  <a href="#तुरंत-शुरू-करें"><img alt="Install" src="https://img.shields.io/badge/Install-176B58?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cGF0aCBkPSJNMTIgMjJWMTIiLz48cGF0aCBkPSJtMTYgMTcgMiAyIDQtNCIvPjxwYXRoIGQ9Ik0yMSAxMS4xMjdWOGEyIDIgMCAwIDAtMS0xLjczbC03LTRhMiAyIDAgMCAwLTIgMGwtNyA0QTIgMiAwIDAgMCAzIDh2OGEyIDIgMCAwIDAgMSAxLjcyOWw3IDRhMiAyIDAgMCAwIDIgLjAwMWwxLjMyLS43NTMiLz48cGF0aCBkPSJNMy4yOSA3IDEyIDEybDguNzEtNSIvPjxwYXRoIGQ9Im03LjUgNC4yNyA4Ljk5NyA1LjE0OCIvPjwvZz48L3N2Zz4%3D&logoColor=white"></a>
  <a href="https://localdive.mertkayacs.com/?utm_source=github&utm_medium=readme&utm_campaign=localdive-repo&utm_content=demo-badge-hi#demo-title"><img alt="Demo" src="https://img.shields.io/badge/Demo-176B58?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48cGF0aCBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIiBkPSJNNSA1YTIgMiAwIDAgMSAzLjAwOC0xLjcyOGwxMS45OTcgNi45OThhMiAyIDAgMCAxIC4wMDMgMy40NThsLTEyIDdBMiAyIDAgMCAxIDUgMTl6Ii8%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="#दस्तावेज़"><img alt="Docs" src="https://img.shields.io/badge/Docs-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48cGF0aCBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIiBkPSJNMTIgNXYxNm04LjAwMS0yQTIgMiAwIDAgMCAyMiAxN1Y1YTIgMiAwIDAgMC0xLjk5OS0yTDE2IDMuMDAyQTUgNSAwIDAgMCAxMiA1YTUgNSAwIDAgMC00LTJINGEyIDIgMCAwIDAtMiAydjEyYTIgMiAwIDAgMCAxLjk5OSAySDhhNSA1IDAgMCAxIDQgMmE1IDUgMCAwIDEgNC0yeiIvPjwvc3ZnPg%3D%3D&logoColor=white"></a>
  <a href="https://localdive.mertkayacs.com/?utm_source=github&utm_medium=readme&utm_campaign=localdive-repo&utm_content=website-badge-hi"><img alt="Website" src="https://img.shields.io/badge/Website-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48Y2lyY2xlIGN4PSIxMiIgY3k9IjEyIiByPSIxMCIvPjxwYXRoIGQ9Ik0xMiAyYTE0LjUgMTQuNSAwIDAgMCAwIDIwYTE0LjUgMTQuNSAwIDAgMCAwLTIwTTIgMTJoMjAiLz48L2c%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="https://www.npmjs.com/package/localdive"><img alt="npm" src="https://img.shields.io/badge/npm-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cGF0aCBkPSJNMTEgMjEuNzNhMiAyIDAgMCAwIDIgMGw3LTRBMiAyIDAgMCAwIDIxIDE2VjhhMiAyIDAgMCAwLTEtMS43M2wtNy00YTIgMiAwIDAgMC0yIDBsLTcgNEEyIDIgMCAwIDAgMyA4djhhMiAyIDAgMCAwIDEgMS43M3oiLz48cGF0aCBkPSJNMTIgMjJWMTIiLz48cG9seWxpbmUgcG9pbnRzPSIzLjI5IDcgMTIgMTIgMjAuNzEgNyIvPjxwYXRoIGQ9Im03LjUgNC4yNyA5IDUuMTUiLz48L2c%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="https://registry.modelcontextprotocol.io/?q=io.github.EschatiaLabs/localdive"><img alt="MCP Registry" src="https://img.shields.io/badge/MCP%20Registry-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cmVjdCB3aWR0aD0iMjAiIGhlaWdodD0iOCIgeD0iMiIgeT0iMiIgcng9IjIiIHJ5PSIyIi8%2BPHJlY3Qgd2lkdGg9IjIwIiBoZWlnaHQ9IjgiIHg9IjIiIHk9IjE0IiByeD0iMiIgcnk9IjIiLz48cGF0aCBkPSJNNiA2aC4wMU02IDE4aC4wMSIvPjwvZz48L3N2Zz4%3D&logoColor=white"></a>
</p>

<a id="demo"></a>

<p align="center">
  <a href="https://localdive.mertkayacs.com/media/localdive-demo-v5-en.mp4">
    <img src="https://raw.githubusercontent.com/EschatiaLabs/localdive/media/demo/v5/hi.webp" alt="localdive के असली इंटरफ़ेस में जवाब रोकने, थीम बदलने, अनुरोध टाइप करने और म्यूट करने का डेमो" width="1200">
  </a>
</p>
<p align="center"><sub>असली इंटरफ़ेस, पहले से तय सत्र।</sub></p>

<div align="center">
<details>
<summary><b>वर्णन वाला डेमो देखें (अंग्रेज़ी में)</b></summary>

https://github.com/user-attachments/assets/b92372a7-d7c9-4b97-8861-c4478f78353d

</details>
</div>

<a id="contributors"></a>
<p align="center"><a href="https://github.com/EschatiaLabs/localdive/graphs/contributors"><img src="https://contrib.rocks/image?repo=EschatiaLabs/localdive&columns=7" alt="योगदानकर्ता"></a></p>

<p align="center"><sub>
<a href="../../README.md">English</a>&nbsp;·&nbsp;<a href="README.tr.md">Türkçe</a>&nbsp;·&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;·&nbsp;<a href="README.es.md">Español</a>&nbsp;·&nbsp;<a href="README.fr.md">Français</a>&nbsp;·&nbsp;<a href="README.pt-BR.md">Português (Brasil)</a>&nbsp;·&nbsp;<a href="README.ar.md">العربية</a>&nbsp;·&nbsp;<a href="README.sw.md">Kiswahili</a>&nbsp;·&nbsp;<a href="README.hi.md"><strong>हिन्दी</strong></a>&nbsp;·&nbsp;<a href="README.bn.md">বাংলা</a>&nbsp;·&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;·&nbsp;<a href="README.ja.md">日本語</a>&nbsp;·&nbsp;<a href="README.ko.md">한국어</a>&nbsp;·&nbsp;<a href="README.md"><strong>सभी भाषाएँ</strong></a>
</sub></p>

> हमारा साथ देना चाहते हैं? प्रायोजन से जुड़ी पूछताछ के लिए: **[founders@eschatialabs.com](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive)**। हम GPU प्रायोजन भी स्वीकार करते हैं।

## तुरंत शुरू करें

डिफ़ॉल्ट मॉडल प्रोफ़ाइल के लिए [Ollama](https://ollama.com) 0.12.11 या नया संस्करण इंस्टॉल करके चलाएँ। निर्णय मॉडल पहले token के logprobs पढ़ता है। इसके बाद localdive इंस्टॉल करें।

किसी भी ऑपरेटिंग सिस्टम पर शुरू करने का सबसे आसान तरीका npm है। इसके लिए [Node.js](https://nodejs.org) 18 या नया और `PATH` में [uv](https://docs.astral.sh/uv/getting-started/installation/) या pipx चाहिए:

```sh
npx localdive
```

`localdive` कमांड हमेशा के लिए रखने के लिए इसे पूरे सिस्टम में इंस्टॉल करें:

```sh
npm install -g localdive
```

### macOS

```sh
brew install eschatialabs/tap/localdive
```

Node.js होने पर इसके बजाय `npx localdive` या `npm install -g localdive` चला सकते हैं।

### Windows

```powershell
scoop bucket add eschatialabs https://github.com/EschatiaLabs/scoop-bucket
scoop install localdive
```

Node.js होने पर इसके बजाय `npx localdive` या `npm install -g localdive` चला सकते हैं।

### Linux

```sh
brew install eschatialabs/tap/localdive
```

Node.js होने पर इसके बजाय `npx localdive` या `npm install -g localdive` चला सकते हैं।

Debian या Ubuntu पर ऑडियो और Qt लाइब्रेरी न हों तो उन्हें इंस्टॉल करें:

```sh
sudo apt install libportaudio2 libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0
```

X11 सेशन इस्तेमाल करें। Wayland पर इस रिलीज़ में इनपुट और स्क्रीन कैप्चर सीमित हैं।

### कोई भी ऑपरेटिंग सिस्टम (npm, pnpm, Bun)

इसके लिए Node.js 18 या नया संस्करण और `PATH` में uv या pipx चाहिए। दोनों न मिलने पर लॉन्चर uv के इंस्टॉलेशन पेज का लिंक दिखाता है।

npm से एक बार चलाएँ या पूरे सिस्टम के लिए इंस्टॉल करें:

```sh
npx localdive
npm install -g localdive
```

pnpm से एक बार चलाएँ या पूरे सिस्टम के लिए इंस्टॉल करें:

```sh
pnpm dlx localdive
pnpm add -g localdive
```

Bun से:

```sh
bunx localdive
```

### सोर्स से

uv के साथ:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

pipx के साथ:

```sh
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

सुझाई गई प्रोफ़ाइल देखें और मॉडल डाउनलोड की अनुमति दें:

```sh
localdive setup
```

असिस्टेंट को एक बार शुरू करें:

```sh
localdive up
```

ट्रे या मेन्यू बार से लॉगिन पर शुरू करें विकल्प चालू करें, या यह कमांड चलाएँ:

```sh
localdive autostart enable
```

यह Skydive की तरह बैकग्राउंड में चलता और सुनता रहता है। बार बंद करने पर वह केवल छिपता है। ट्रे या मेन्यू बार आइकन से उसे फिर दिखाएँ, माइक्रोफ़ोन म्यूट करें, वॉइस जवाब चालू या बंद करें, लॉगिन पर शुरू करना सक्षम करें या ऐप बंद करें।

फिर कोई काम आज़माएँ:

```sh
localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"
```

ऑपरेटिंग सिस्टम की अनुमतियों, X11 और Wayland संबंधी जानकारी और इंस्टॉलर विकल्पों के लिए [इंस्टॉलेशन गाइड](../install.md) पढ़ें।

## अपने कंप्यूटर से बात करें

`localdive up` एक बार चलाएँ और बोलें। localdive बैकग्राउंड में तैयार रहता है और सोचते, जवाब देते तथा काम करते समय भी सुनता रहता है। आप इसे कभी भी म्यूट कर सकते हैं।

- **हमेशा तैयार रहता है।** ट्रे या मेन्यू बार आइकन से localdive तुरंत उपलब्ध रहता है। हर लॉगिन के बाद इसे तैयार रखने के लिए लॉगिन पर शुरू करें विकल्प चालू करें।
- **सुनता रहता है।** माइक्रोफ़ोन खुला होने पर फ़्लोटिंग बार आपकी बात साथ-साथ दिखाता है और जवाब स्क्रीन पर लिखता है।
- **जवाब स्क्रीन पर दिखते हैं और आवाज़ वैकल्पिक है।** जवाब बार में पढ़ें या स्पीकर चालू करके उसे वाक्य-दर-वाक्य सुनें।
- **आप बीच में रोक सकते हैं।** localdive के बोलते या काम करते समय बोलें और वह रुक जाएगा। काम रद्द करने के लिए "stop" कहें।
- **आप सुधार दे सकते हैं।** काम के दौरान नया निर्देश दें। वह पुराना काम छोड़कर आपके सुधार को संदर्भ बनाएगा।
- **आप टाइप भी कर सकते हैं।** वही फ़ील्ड लिखी हुई रिक्वेस्ट लेता है।

स्पीकर इस्तेमाल करने पर localdive अपनी ही आवाज़ सुन सकता है। हेडफ़ोन बेहतर काम करते हैं। सेटिंग के लिए [डुप्लेक्स सेशन](../duplex.md) और [वॉइस](../voice.md) दस्तावेज़ पढ़ें।

<table>
  <tr>
    <td width="50%"><img src="../assets/overlay/overlay-light-listening@2x.png" alt="लाइट मोड में localdive की सुनने वाली बार"></td>
    <td width="50%"><img src="../assets/overlay/overlay-dark-acting@2x.png" alt="डार्क मोड में localdive की कार्रवाई बार और पॉइंटर"></td>
  </tr>
  <tr>
    <td align="center"><sub>लाइट मोड में सुनना</sub></td>
    <td align="center"><sub>डार्क मोड में कार्रवाई</sub></td>
  </tr>
</table>
<p align="center"><sub>अंदर दिए गए FakeSession से रेंडर किया गया। स्थायी बार अनुरोध आने पर फैलती है और अनुरोधों के बीच छोटे निष्क्रिय संकेतक में सिमट जाती है।</sub></p>

## यह क्या करता है

- **निर्णय लूप** एक फ़ॉरवर्ड पास और प्रायिकता से हर कार्रवाई चुनता है। वैकल्पिक भाषा मॉडल जवाब, टाइप किया जाने वाला टेक्स्ट और बोले जाने वाले स्टेटस लिखता है।
- **Do मोड** काम पूरा करता है। यह क्लिक, टाइप, स्क्रॉल, ड्रैग, ऐप खोलने और कुंजी दबाने का काम कर सकता है।
- **Show me मोड** सही कंट्रोल की ओर इशारा करता है, घेरा या बॉक्स बनाता है और अगला कदम समझाता है। इस मोड में यह क्लिक नहीं करता।
- **वॉइस** सुनती रहती है, ट्रांसक्रिप्ट और जवाब स्क्रीन पर दिखाती है और आपके चाहने पर बोलती है।
- **MCP** दूसरे एजेंट को स्थानीय स्क्रीन, इनपुट और वॉइस टूल देता है।
- **Hermes Agent प्लगइन** यही टूल नेटिव प्लगइन के रूप में उपलब्ध कराता है।

लंबे समय तक चलने वाला ओवरले, वॉइस इनपुट और ग्लोबल हॉटकी दिखाने के लिए:

```sh
localdive up
```

ऑटोमेशन के बिना निर्देश माँगें:

```sh
localdive do "Show me where to change the wallpaper" --show
localdive point "the Save button"
```

किसी रिक्वेस्ट को `act`, `show`, `answer` या `ask` पर भेजें:

```sh
localdive run "Show me where to change the wallpaper"
```

[Do और Show me](../modes.md), [वॉइस](../voice.md) और [सुरक्षा](../safety.md) पढ़ें।

## यह कैसे काम करता है

localdive के चार स्थानीय हिस्से हैं। हर हिस्सा बदला जा सकता है और आप इनमें से कोई भी संयोजन इस्तेमाल कर सकते हैं:

1. **वॉइस, वैकल्पिक:** VoxCPM बोलने और आवाज़ क्लोन करने की सुविधा देता है। हल्का sherpa-onnx तरीका बोलने के लिए Kokoro या Piper और सुनने के लिए Moonshine इस्तेमाल करता है। आप इसके बजाय टाइप कर सकते हैं।
2. **Deixis, क्लिकर और पॉइंटर:** स्क्रीन देखता है और लक्ष्य की ओर इशारा या उस पर क्लिक करता है।
3. **निर्णय मॉडल:** हर कार्रवाई चुनता है। अंग्रेज़ी के लिए Deem-4B, तुर्की के लिए Karar-4B, जर्मन के लिए Wähler-4B, कोई सामान्य Qwen मॉडल या logprobs देने वाला दूसरा मॉडल चुनें।
4. **भाषा मॉडल, वैकल्पिक:** बोले या लिखे जाने वाले जवाब, टाइप किया जाने वाला टेक्स्ट और असिस्टेंट के जवाब तैयार करता है।

चारों हिस्सों को साथ इस्तेमाल करके ऐसा वॉइस असिस्टेंट पाएँ जो आपका कंप्यूटर चलाए, या केवल क्लिकर, यानी Deixis और निर्णय मॉडल, को CLI, MCP क्लाइंट या Hermes से चलाएँ।

हर कार्रवाई के लिए localdive स्क्रीन कैप्चर करता है और ऑपरेटिंग सिस्टम की एक्सेसिबिलिटी ट्री पढ़ता है। निर्णय मॉडल एक छोटे लेबल वाले एक्शन सेट को एक फ़ॉरवर्ड पास में स्कोर करता है और localdive पहले जवाब token से प्रायिकताएँ पढ़ता है। `act_min_confidence` या उससे ऊपर localdive सुरक्षा नीति लागू करने के बाद कार्रवाई करता है। इससे नीचे वह आपसे पूछता है। एक्सेसिबल एलिमेंट बॉक्स लक्ष्य देते हैं और Deixis विज़ुअल विकल्प के रूप में काम करता है। हर कार्रवाई के बाद अगला निर्णय लेने से पहले localdive स्क्रीन में बदलाव की जाँच करता है।

पुराना भाषा मॉडल टूल-कॉल लूप `--planner llm` के साथ उपलब्ध है। [मॉडल](../models.md), [आर्किटेक्चर](../architecture.md) और [कॉन्फ़िगरेशन](../configuration.md) देखें।

## localdive और Skydive

यह तुलना 14 दिसंबर 2026 को प्रकाशित लॉन्च तथ्यों पर आधारित है। localdive एक स्वतंत्र प्रोजेक्ट है और OpenAI से संबद्ध नहीं है।

| | localdive | OpenAI Skydive |
|---|---|---|
| प्लेटफ़ॉर्म | Windows, macOS, Linux | लॉन्च के समय macOS के लिए ChatGPT डेस्कटॉप ऐप |
| कीमत | मुफ़्त, Apache-2.0 | $100 या $500 प्रति माह के Pro प्लान; Business Premium उपयोगकर्ता भी पात्र |
| क्षेत्र | कोई क्षेत्रीय रोक नहीं | लॉन्च के समय Pro रोलआउट में EEA, UK और Switzerland शामिल नहीं |
| मॉडल | स्थानीय निर्णय मॉडल कार्रवाई चुनता है; भाषा और grounding मॉडल शब्द व लक्ष्य संभालते हैं | क्लाउड में OpenAI GPT-6 परिवार |
| स्क्रीन और ऑडियो | स्थानीय endpoints के साथ आपकी मशीन पर रहते हैं | स्क्रीन इमेज और ऑडियो OpenAI को स्ट्रीम होते हैं |
| ओपन सोर्स | Apache-2.0 | उद्धृत लॉन्च तथ्यों में सोर्स रिलीज़ दर्ज नहीं है |
| MCP | स्थानीय MCP सर्वर और Hermes Agent प्लगइन | उद्धृत लॉन्च तथ्यों में MCP इंटरफ़ेस दर्ज नहीं है |

दोनों उत्पाद अलग विकल्प चुनते हैं। अन्य स्थानीय और होस्ट किए गए विकल्पों के लिए [स्रोत-आधारित तुलना](../comparison.md) देखें।

## मॉडल

`src/localdive/models.toml` की प्रोफ़ाइल मुख्य मॉडल और grounding मॉडल चुनती हैं। मुख्य मॉडल ही डिफ़ॉल्ट निर्णय मॉडल भी है, इसलिए निर्णय लूप को अतिरिक्त डाउनलोड नहीं चाहिए। ये टैग कोड के साथ दिए गए मान हैं।

| प्रोफ़ाइल | हार्डवेयर मार्गदर्शन | मुख्य और डिफ़ॉल्ट निर्णय मॉडल | विज़न |
|---|---|---|---|
| `tiny` | CPU, 8 GB RAM | `qwen3.5:2b` | `mertkayacs/deixis-0.8b:q4_k_m` |
| `balanced` | 16 GB RAM | `qwen3.5:4b` | `mertkayacs/deixis-4b:q4_k_m` |
| `max` | 24 GB GPU या 32 GB RAM वाला Apple Silicon | `qwen3.5:27b` | `mertkayacs/deixis-4b:q4_k_m` |
| `hermes` | 16 GB RAM | `hermes3:8b` | `mertkayacs/deixis-4b:q4_k_m` |

```sh
localdive models list
localdive models pull balanced
```

मुख्य और विज़न मॉडल को किसी भी OpenAI-संगत सर्वर से जोड़ा जा सकता है। कस्टम निर्णय endpoint को पहले token के logprobs लौटाने होंगे। endpoint, निर्णय मॉडल और एडेप्टर सेटिंग के लिए [मॉडल](../models.md) और [कॉन्फ़िगरेशन](../configuration.md) देखें।

## अपने एजेंट से इस्तेमाल करें

सोर्स रिपॉज़िटरी से MCP इस कमांड से शुरू करें:

```sh
uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

मौजूदा इंस्टॉलेशन सीधे `localdive mcp` चला सकता है।

### Hermes Agent

यह एंट्री `~/.hermes/config.yaml` में जोड़ें:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

नेटिव प्लगइन इस रिपॉज़िटरी के क्लोन से उपलब्ध है:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
```

[Hermes गाइड](../hermes.md) देखें।

### Claude Desktop

यह एंट्री `claude_desktop_config.json` में मिलाएँ और Claude Desktop फिर शुरू करें:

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

किसी प्रोजेक्ट के लिए `.cursor/mcp.json` या सभी प्रोजेक्ट के लिए `~/.cursor/mcp.json` में जोड़ें:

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

`~/.codex/config.toml` में जोड़ें:

```toml
[mcp_servers.localdive]
command = "uvx"
args = ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

### OpenCode

`opencode.jsonc` में जोड़ें:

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

अन्य क्लाइंट और प्रोवाइडर प्रीसेट [docs/integrations](../integrations/README.md) में पाएँ या [MCP गाइड](../mcp.md) पढ़ें।

## सुरक्षा

- स्क्रीन टेक्स्ट को अविश्वसनीय डेटा माना जाता है और वह नया काम अधिकृत नहीं कर सकता।
- जोखिम वाले एक्शन को पुष्टि चाहिए, जब तक आप साफ़ तौर पर `--yolo` या `--allow-risky` न चलाएँ।
- `--dry-run` माउस या कीबोर्ड इनपुट भेजे बिना तय एक्शन दिखाता है।
- Escape दो बार दबाने, Stop बटन या Ctrl+C से मौजूदा काम रुकता है।
- एक्शन आपकी मशीन पर JSONL में दर्ज होते हैं।

## गोपनीयता

कोई टेलीमेट्री या अकाउंट नहीं। स्थानीय endpoints के साथ स्क्रीनशॉट, ऑडियो और मॉडल prompts आपके कंप्यूटर पर रहते हैं। स्थानीय स्पीच मॉडल माइक्रोफ़ोन ऑडियो को आपकी मशीन पर प्रोसेस करता है। इंस्टॉलेशन और पहली मॉडल डाउनलोड के लिए नेटवर्क चाहिए। दूर का मॉडल endpoint चुनने पर यह सीमा बदलती है, जैसा [कॉन्फ़िगरेशन](../configuration.md) में बताया गया है। MCP क्लाइंट को टूल परिणाम मिलते हैं, इसलिए होस्ट किए गए एजेंट का स्क्रीनशॉट और ट्रांसक्रिप्ट के लिए अपना डेटा रास्ता होता है।

## दस्तावेज़

- [इंस्टॉलेशन](../install.md)
- [मॉडल](../models.md)
- [वॉइस](../voice.md)
- [डुप्लेक्स सेशन](../duplex.md)
- [Do और Show me](../modes.md)
- [कॉन्फ़िगरेशन](../configuration.md)
- [MCP](../mcp.md) और [Hermes Agent](../hermes.md)
- [सुरक्षा](../safety.md)
- [समस्या निवारण](../troubleshooting.md)
- [तुलना](../comparison.md)
- [आर्किटेक्चर](../architecture.md)
- [FAQ](../faq.md)
- [README अनुवाद](README.md)

## रोडमैप

तय काम और मौजूदा प्लेटफ़ॉर्म सीमाओं के लिए [ROADMAP.md](../../ROADMAP.md) देखें।

## योगदान

[CONTRIBUTING.md](../../CONTRIBUTING.md) पढ़ें, [good first issues](https://github.com/EschatiaLabs/localdive/labels/good%20first%20issue) देखें या [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions) में शामिल हों। सेटअप सवाल, हार्डवेयर परिणाम और दस्तावेज़ सुधार आमंत्रित हैं।

## अक्सर पूछे जाने वाले सवाल

### क्या Skydive का मुफ़्त विकल्प है?

localdive मुफ़्त है और Apache-2.0 लाइसेंस वाला है। यह बिना सब्सक्रिप्शन या अकाउंट के आपके हार्डवेयर पर मॉडल चलाता है। आपके हार्डवेयर, बिजली और अलग मॉडल शर्तें लागू रहती हैं।

### क्या यह Windows पर चलता है?

हाँ। सामान्य Windows ऐप समर्थित हैं। अधिक अनुमति वाले ऐप को नियंत्रित करने के लिए localdive को भी अधिक अनुमति वाली विंडो में चलना होगा। [इंस्टॉलेशन गाइड](../install.md) इस अनुमति सीमा को समझाती है।

### क्या यह हर समय सुनता है?

localdive एक बार शुरू होकर बैकग्राउंड में तैयार रहता है। वॉइस चालू और माइक्रोफ़ोन अनम्यूट होने पर वह खुला रहता है, ताकि आप बिना हॉटकी बोल सकें। ट्रे या म्यूट हॉटकी से म्यूट करें, push-to-talk चुनें या सुनना बंद करें। स्थानीय endpoints के साथ स्पीच मॉडल ऑडियो आपकी मशीन पर प्रोसेस करता है।

### इसे किन मॉडल की ज़रूरत है?

डिफ़ॉल्ट प्रोफ़ाइल मुख्य और निर्णय मॉडल के लिए Qwen या Hermes तथा Ollama के ज़रिए विज़न के लिए Deixis इस्तेमाल करती हैं। निर्णय मॉडल मुख्य मॉडल को फिर इस्तेमाल करता है, इसलिए अलग डाउनलोड नहीं चाहिए। वॉइस sherpa-onnx मॉडल इस्तेमाल करती है। आप OpenAI-संगत endpoint से उपलब्ध दूसरा मॉडल भी सेट कर सकते हैं।

### क्या कोई डेटा मेरे कंप्यूटर से बाहर जाता है?

स्थानीय endpoints के साथ स्क्रीन इमेज, ऑडियो और prompts आपके कंप्यूटर पर रहते हैं। localdive में टेलीमेट्री नहीं है और इसे अकाउंट नहीं चाहिए। इंस्टॉलर और पहली मॉडल डाउनलोड नेटवर्क इस्तेमाल करते हैं। localdive से खुले ऐप का अपना नेटवर्क व्यवहार बना रहता है। MCP क्लाइंट को टूल परिणाम मिलते हैं और होस्ट किया गया क्लाइंट उन्हें अपने प्रोवाइडर को भेज सकता है।

### क्या Claude या Hermes इसे इस्तेमाल कर सकते हैं?

हाँ। Claude Desktop, Claude Code और Hermes Agent MCP से जुड़ सकते हैं। Hermes Agent में 12 टूल वाला प्लगइन भी है। [MCP](../mcp.md) और [Hermes](../hermes.md) देखें।

### यह Clicky से कैसे अलग है?

ओपन सोर्स Clicky रिपॉज़िटरी macOS के लिए एक सहायक और प्रशिक्षक बताती है, जिसकी दर्ज पाइपलाइन बाहरी सेवाएँ इस्तेमाल करती है। localdive अपनी मॉडल पाइपलाइन स्थानीय रूप से चलाता है, Windows, macOS और Linux को समर्थन देता है, Do और Show me मोड देता है और MCP तथा Hermes टूल उपलब्ध कराता है। यह तुलना Clicky रिपॉज़िटरी की है, अलग HeyClicky सेवा की नहीं।

### क्या Linux Wayland पर चलता है?

X11 पूरी तरह समर्थित है। Wayland पर X11 सेशन या XWayland इस्तेमाल करें और `localdive doctor` चलाएँ। नेटिव portal और ydotool backend [रोडमैप](../../ROADMAP.md) में हैं।

## स्टार इतिहास

[![स्टार इतिहास चार्ट](https://api.star-history.com/svg?repos=EschatiaLabs/localdive&type=Date)](https://star-history.com/#EschatiaLabs/localdive&Date)

अगर localdive उपयोगी है, तो रिपॉज़िटरी को बाद में खोजने और दूसरों तक पहुँचाने के लिए स्टार दें।

## इन प्रोजेक्ट पर आधारित

localdive [mss](https://github.com/BoboTiG/python-mss), [pynput](https://github.com/moses-palmer/pynput), [Pillow](https://python-pillow.org/), [httpx](https://www.python-httpx.org/), [Typer](https://typer.tiangolo.com/), [platformdirs](https://platformdirs.readthedocs.io/), [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [NumPy](https://numpy.org/), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), [sounddevice](https://python-sounddevice.readthedocs.io/), [PySide6](https://www.qt.io/qt-for-python), [pyobjc](https://pyobjc.readthedocs.io/), [UI Automation for Windows](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows), [Ollama](https://ollama.com/) और [uv](https://docs.astral.sh/uv/) इस्तेमाल करता है।

## लाइसेंस

Apache-2.0. मॉडल वेट और वॉइस एसेट के अपने लाइसेंस हैं, जो उनके स्रोतों के साथ मॉडल रजिस्ट्री में दिए गए हैं।

[Eschatia Labs](https://eschatialabs.com) द्वारा निर्मित।

---

<sub>यह प्रोजेक्ट पसंद आया? [प्रायोजक बनें](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive) और अपनी कंपनी या प्रोडक्ट को यहाँ दिखाएँ।</sub>
