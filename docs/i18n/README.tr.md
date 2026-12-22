<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../brand/svg/localdive-logo-on-dark.svg">
    <img src="../brand/svg/localdive-logo-on-light.svg" alt="localdive" width="260">
  </picture>
</p>

<h1 align="center">Bilgisayarınızla konuşun. İstediğiniz işi yapar.</h1>

<p align="center">
  <b>OpenAI Skydive'ın tamamen yerel olarak çalışan, ücretsiz ve açık kaynaklı 1 numaralı alternatifi.</b><br>
  localdive, kendi Mac, Windows veya Linux bilgisayarınızda çalışan modellerle sizi dinler, yanıt verir, ekranda işaret eder ve tıklar.
</p>

<!-- mcp-name: io.github.EschatiaLabs/localdive -->
<p align="center">
  <a href="https://www.npmjs.com/package/localdive"><img alt="npm sürümü" src="https://img.shields.io/npm/v/localdive?style=flat-square&logo=npm&label=npm&color=176B58"></a>
  <a href="../../LICENSE"><img alt="Lisans" src="https://img.shields.io/badge/license-Apache--2.0-14231E?style=flat-square"></a>
  <a href="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/EschatiaLabs/localdive/ci.yml?branch=main&style=flat-square&label=CI"></a>
  <img alt="macOS, Windows ve Linux" src="https://img.shields.io/badge/macOS%20%7C%20Windows%20%7C%20Linux-14231E?style=flat-square">
  <img alt="Python 3.11, 3.12 ve 3.13" src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-14231E?style=flat-square">
  <a href="https://github.com/EschatiaLabs/localdive"><img alt="Yıldızlar" src="https://img.shields.io/github/stars/EschatiaLabs/localdive?style=flat-square&logo=github&color=8A6D3B"></a>
  <a href="https://github.com/EschatiaLabs/localdive/discussions"><img alt="Tartışmalar" src="https://img.shields.io/badge/Discussions-14231E?style=flat-square"></a>
  <a href="https://github.com/EschatiaLabs/localdive/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22"><img alt="Yeni başlayanlara uygun konular" src="https://img.shields.io/github/issues/EschatiaLabs/localdive/good%20first%20issue?style=flat-square&label=good%20first%20issues&color=176B58"></a>
  <a href="https://github.com/EschatiaLabs/localdive/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22help%20wanted%22"><img alt="Yardım beklenen konular" src="https://img.shields.io/github/issues/EschatiaLabs/localdive/help%20wanted?style=flat-square&label=help%20wanted&color=14231E"></a>
</p>

<p align="center">
  <a href="#install"><img alt="Install" src="https://img.shields.io/badge/Install-176B58?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cGF0aCBkPSJNMTIgMjJWMTIiLz48cGF0aCBkPSJtMTYgMTcgMiAyIDQtNCIvPjxwYXRoIGQ9Ik0yMSAxMS4xMjdWOGEyIDIgMCAwIDAtMS0xLjczbC03LTRhMiAyIDAgMCAwLTIgMGwtNyA0QTIgMiAwIDAgMCAzIDh2OGEyIDIgMCAwIDAgMSAxLjcyOWw3IDRhMiAyIDAgMCAwIDIgLjAwMWwxLjMyLS43NTMiLz48cGF0aCBkPSJNMy4yOSA3IDEyIDEybDguNzEtNSIvPjxwYXRoIGQ9Im03LjUgNC4yNyA4Ljk5NyA1LjE0OCIvPjwvZz48L3N2Zz4%3D&logoColor=white"></a>
  <a href="https://localdive.info/tr/?utm_source=github&utm_medium=readme&utm_campaign=localdive-repo&utm_content=demo-badge-tr#demo-title"><img alt="Demo" src="https://img.shields.io/badge/Demo-176B58?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48cGF0aCBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIiBkPSJNNSA1YTIgMiAwIDAgMSAzLjAwOC0xLjcyOGwxMS45OTcgNi45OThhMiAyIDAgMCAxIC4wMDMgMy40NThsLTEyIDdBMiAyIDAgMCAxIDUgMTl6Ii8%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="#belgeler"><img alt="Docs" src="https://img.shields.io/badge/Docs-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48cGF0aCBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIiBkPSJNMTIgNXYxNm04LjAwMS0yQTIgMiAwIDAgMCAyMiAxN1Y1YTIgMiAwIDAgMC0xLjk5OS0yTDE2IDMuMDAyQTUgNSAwIDAgMCAxMiA1YTUgNSAwIDAgMC00LTJINGEyIDIgMCAwIDAtMiAydjEyYTIgMiAwIDAgMCAxLjk5OSAySDhhNSA1IDAgMCAxIDQgMmE1IDUgMCAwIDEgNC0yeiIvPjwvc3ZnPg%3D%3D&logoColor=white"></a>
  <a href="https://localdive.info/tr/?utm_source=github&utm_medium=readme&utm_campaign=localdive-repo&utm_content=website-badge-tr"><img alt="Website" src="https://img.shields.io/badge/Website-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48Y2lyY2xlIGN4PSIxMiIgY3k9IjEyIiByPSIxMCIvPjxwYXRoIGQ9Ik0xMiAyYTE0LjUgMTQuNSAwIDAgMCAwIDIwYTE0LjUgMTQuNSAwIDAgMCAwLTIwTTIgMTJoMjAiLz48L2c%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="https://www.npmjs.com/package/localdive"><img alt="npm" src="https://img.shields.io/badge/npm-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cGF0aCBkPSJNMTEgMjEuNzNhMiAyIDAgMCAwIDIgMGw3LTRBMiAyIDAgMCAwIDIxIDE2VjhhMiAyIDAgMCAwLTEtMS43M2wtNy00YTIgMiAwIDAgMC0yIDBsLTcgNEEyIDIgMCAwIDAgMyA4djhhMiAyIDAgMCAwIDEgMS43M3oiLz48cGF0aCBkPSJNMTIgMjJWMTIiLz48cG9seWxpbmUgcG9pbnRzPSIzLjI5IDcgMTIgMTIgMjAuNzEgNyIvPjxwYXRoIGQ9Im03LjUgNC4yNyA5IDUuMTUiLz48L2c%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="https://registry.modelcontextprotocol.io/?q=io.github.EschatiaLabs/localdive"><img alt="MCP Registry" src="https://img.shields.io/badge/MCP%20Registry-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cmVjdCB3aWR0aD0iMjAiIGhlaWdodD0iOCIgeD0iMiIgeT0iMiIgcng9IjIiIHJ5PSIyIi8%2BPHJlY3Qgd2lkdGg9IjIwIiBoZWlnaHQ9IjgiIHg9IjIiIHk9IjE0IiByeD0iMiIgcnk9IjIiLz48cGF0aCBkPSJNNiA2aC4wMU02IDE4aC4wMSIvPjwvZz48L3N2Zz4%3D&logoColor=white"></a>
</p>

<a id="demo"></a>

<p align="center">
  <a href="https://localdive.info/media/localdive-demo-v5-tr.mp4">
    <img src="https://raw.githubusercontent.com/EschatiaLabs/localdive/media/demo/v5/tr.webp" alt="Yanıtı kesme, temayı değiştirme, istek yazma ve sessize alma adımlarını gösteren gerçek localdive arayüzü" width="1200">
  </a>
</p>
<p align="center"><sub>Gerçek arayüz, senaryolu oturum.</sub></p>

<div align="center">
<details>
<summary><b>30 saniyelik demoyu sesli izleyin</b></summary>

https://github.com/user-attachments/assets/da34d2e6-b15f-401c-9997-2b272642d655

</details>
</div>

Bir kez başlatın ve konuşun. localdive arka planda hazır bekler; düşünürken, yanıt verirken ve çalışırken de sizi dinlemeyi sürdürür. Claude, Cursor, Codex, Hermes Agent veya başka bir MCP istemcisini bağladığınızda o ajan yerel ekran, giriş ve ses araçlarına erişir.

<a id="contributors"></a>
<p align="center">
  <a href="https://github.com/mertkayacs"><img src="https://github.com/mertkayacs.png?size=64" width="48" height="48" alt="mertkayacs"></a>
  <a href="https://github.com/Tretboot"><img src="https://github.com/Tretboot.png?size=64" width="48" height="48" alt="Tretboot"></a>
  <a href="https://github.com/luckey8031"><img src="https://github.com/luckey8031.png?size=64" width="48" height="48" alt="luckey8031"></a>
  <a href="https://github.com/suirindo"><img src="https://github.com/suirindo.png?size=64" width="48" height="48" alt="suirindo"></a>
  <a href="https://github.com/kanalia7355"><img src="https://github.com/kanalia7355.png?size=64" width="48" height="48" alt="kanalia7355"></a>
  <a href="https://github.com/inanitynoupcase"><img src="https://github.com/inanitynoupcase.png?size=64" width="48" height="48" alt="inanitynoupcase"></a>
  <a href="https://github.com/Pybsama"><img src="https://github.com/Pybsama.png?size=64" width="48" height="48" alt="Pybsama"></a>
  <a href="https://github.com/zt90nqm"><img src="https://github.com/zt90nqm.png?size=64" width="48" height="48" alt="zt90nqm"></a>
  <a href="https://github.com/dyagdi"><img src="https://github.com/dyagdi.png?size=64" width="48" height="48" alt="dyagdi"></a>
  <a href="https://github.com/loaff123"><img src="https://github.com/loaff123.png?size=64" width="48" height="48" alt="loaff123"></a>
  <a href="https://github.com/A3GlS"><img src="https://github.com/A3GlS.png?size=64" width="48" height="48" alt="A3GlS"></a>
  <a href="https://github.com/askadityapandey"><img src="https://github.com/askadityapandey.png?size=64" width="48" height="48" alt="askadityapandey"></a>
  <a href="https://github.com/ap0calypse9"><img src="https://github.com/ap0calypse9.png?size=64" width="48" height="48" alt="ap0calypse9"></a>
  <a href="https://github.com/RishiGoswami-code"><img src="https://github.com/RishiGoswami-code.png?size=64" width="48" height="48" alt="RishiGoswami-code"></a>
  <a href="https://github.com/Song-d-s"><img src="https://github.com/Song-d-s.png?size=64" width="48" height="48" alt="Song-d-s"></a>
  <a href="https://github.com/bferanmi806-sketch"><img src="https://github.com/bferanmi806-sketch.png?size=64" width="48" height="48" alt="bferanmi806-sketch"></a>
  <a href="https://github.com/jay23606"><img src="https://github.com/jay23606.png?size=64" width="48" height="48" alt="jay23606"></a>
  <a href="https://github.com/khushiYadav-01"><img src="https://github.com/khushiYadav-01.png?size=64" width="48" height="48" alt="khushiYadav-01"></a>
  <a href="https://github.com/pranaykhodade1922-dot"><img src="https://github.com/pranaykhodade1922-dot.png?size=64" width="48" height="48" alt="pranaykhodade1922-dot"></a>
  <a href="https://github.com/rajvveer"><img src="https://github.com/rajvveer.png?size=64" width="48" height="48" alt="rajvveer"></a>
  <a href="https://github.com/tolgacodes-dev"><img src="https://github.com/tolgacodes-dev.png?size=64" width="48" height="48" alt="tolgacodes-dev"></a>
  <a href="https://github.com/Erfouni"><img src="https://github.com/Erfouni.png?size=64" width="48" height="48" alt="Erfouni"></a>
  <a href="https://github.com/varun29-git"><img src="https://github.com/varun29-git.png?size=64" width="48" height="48" alt="varun29-git"></a>
  <a href="https://github.com/MikhailSagalaev"><img src="https://github.com/MikhailSagalaev.png?size=64" width="48" height="48" alt="MikhailSagalaev"></a>
  <a href="https://github.com/princsh"><img src="https://github.com/princsh.png?size=64" width="48" height="48" alt="princsh"></a>
  <a href="https://github.com/yyh9527J"><img src="https://github.com/yyh9527J.png?size=64" width="48" height="48" alt="yyh9527J"></a>
</p>

<p align="center"><sub>
<a href="../../README.md">English</a>&nbsp;·&nbsp;<a href="README.tr.md"><strong>Türkçe</strong></a>&nbsp;·&nbsp;<a href="README.de.md">Deutsch</a>&nbsp;·&nbsp;<a href="README.es.md">Español</a>&nbsp;·&nbsp;<a href="README.fr.md">Français</a>&nbsp;·&nbsp;<a href="README.pt-BR.md">Português (Brasil)</a>&nbsp;·&nbsp;<a href="README.ar.md">العربية</a>&nbsp;·&nbsp;<a href="README.sw.md">Kiswahili</a>&nbsp;·&nbsp;<a href="README.hi.md">हिन्दी</a>&nbsp;·&nbsp;<a href="README.bn.md">বাংলা</a>&nbsp;·&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;·&nbsp;<a href="README.ja.md">日本語</a>&nbsp;·&nbsp;<a href="README.ko.md">한국어</a>&nbsp;·&nbsp;<a href="README.md"><strong>Tüm diller</strong></a>
</sub></p>

> Bize destek olmak ister misiniz? Sponsorluk için: **[founders@eschatialabs.com](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive)**. GPU sponsorluklarını da kabul ediyoruz.

<a id="quick-start"></a><a id="install"></a><a id="hızlı-başlangıç"></a>

## Kurulum

Önce [Ollama](https://ollama.com)'nın 0.12.11 veya daha yeni bir sürümünü kurup başlatın. Varsayılan modeller Ollama üzerinde çalışır ve karar modeli ilk token için hesaplanan logaritmik olasılıkları (logprobs) Ollama'dan okur. Ardından sisteminize uygun satırı seçin.

**Node.js 18 veya daha yeni bir sürümün kurulu olduğu her işletim sistemi.** Sistem genelinde kurmadan bir kez çalıştırın:

```sh
npx localdive
```

Ya da `localdive` komutunu bilgisayarınızda kalıcı olarak tutun:

```sh
npm install -g localdive
```

**Homebrew ile macOS ve Linux:**

```sh
brew install eschatialabs/tap/localdive
```

**Scoop ile Windows**, PowerShell'de:

```powershell
scoop bucket add eschatialabs https://github.com/EschatiaLabs/scoop-bucket
scoop install localdive
```

Homebrew ve Scoop uv'yi sizin için kurar. npm başlatıcısı için `PATH` üzerinde uv veya pipx bulunmalıdır. İkisi de yoksa başlatıcı uv kurulum sayfasının bağlantısını gösterir.

<details>
<summary><strong>pnpm, Bun, uv, pipx ve Linux kitaplıkları</strong></summary>

pnpm ile bir kez çalıştırın ya da sistem genelinde kurun:

```sh
pnpm dlx localdive
pnpm add -g localdive
```

Bun ile:

```sh
bunx localdive
```

uv ile kaynaktan:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

pipx ile kaynaktan:

```sh
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

Debian veya Ubuntu'da ses ve Qt kitaplıkları eksikse kurun:

```sh
sudo apt install libportaudio2 libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0
```

Linux'ta X11 oturumu kullanın. Bu sürümde Wayland oturumlarında giriş ve ekran yakalama desteği sınırlıdır.

</details>

### İlk çalıştırma

localdive donanımınızı kontrol etsin, bir model profili seçsin ve onayınızdan sonra modelleri indirsin:

```sh
localdive setup
```

Asistanı başlatın. Sistem tepsisinde veya menü çubuğunda kalır ve tıpkı Skydive gibi sizi dinlemeyi sürdürür:

```sh
localdive up
```

Ardından ona bir görev verin:

```sh
localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"
```

Oturum açtığınızda hazır olması için sistem tepsisinden veya menü çubuğundan "Oturum açılışında başlat" seçeneğini etkinleştirin ya da şu komutu çalıştırın:

```sh
localdive autostart enable
```

Çubuğu kapattığınızda yalnızca çubuk gizlenir. Sistem tepsisindeki veya menü çubuğundaki simgeyle çubuğu yeniden gösterebilir, mikrofonu sessize alabilir, sesli yanıtları açıp kapatabilir ve uygulamadan çıkabilirsiniz. İşletim sistemi izinleri, X11 ve Wayland ile tüm kurulum seçenekleri için [kurulum kılavuzuna](../install.md) bakın.

## Bilgisayarınızla konuşun

`localdive up` komutunu bir kez çalıştırıp konuşmaya başlayın. localdive arka planda hazır bekler. Düşünürken, yanıt verirken ve bir görevi yerine getirirken de sizi dinler. Mikrofonu istediğiniz an sessize alabilirsiniz.

- **Hazır bekler.** Sistem tepsisindeki veya menü çubuğundaki simgeden localdive'a her an ulaşabilirsiniz. Oturum açar açmaz kullanabilmek için "Oturum açılışında başlat" seçeneğini etkinleştirin.
- **Dinlemeyi sürdürür.** Mikrofon açıkken yüzen çubuk, siz konuştukça söylediklerinizi gösterir ve yanıtı ekrana yazar.
- **Yanıtlar ekranda görünür. Ses isteğe bağlıdır.** Yanıtı çubuktan okuyabilir veya hoparlörü açıp cümle cümle dinleyebilirsiniz.
- **Sözünü kesebilirsiniz.** localdive konuşurken ya da çalışırken siz konuşmaya başlarsanız durur. Görevi iptal etmek için "dur" deyin.
- **Talimatınızı düzeltebilirsiniz.** Görev sürerken yeni bir talimat verirseniz localdive önceki talimatı bırakır. Düzeltmeniz yeni bağlam olur.
- **İsterseniz yazın.** Aynı alana isteğinizi yazarak da verebilirsiniz.

Hoparlör kullanıldığında localdive kendi sesini duyabilir. Kulaklık en iyi sonucu verir. Ayarlar için [çift yönlü oturumlar](../duplex.md) ve [ses](../voice.md) belgelerini okuyun.

<table>
  <tr>
    <td width="50%"><img src="../assets/overlay/overlay-light-listening@2x.png" alt="Açık modda localdive dinleme çubuğu"></td>
    <td width="50%"><img src="../assets/overlay/overlay-dark-acting@2x.png" alt="Koyu modda localdive eylem çubuğu ve işaretçisi"></td>
  </tr>
  <tr>
    <td align="center"><sub>Açık modda dinleme</sub></td>
    <td align="center"><sub>Koyu modda eylem</sub></td>
  </tr>
</table>
<p align="center"><sub>Yerleşik FakeSession ile oluşturuldu. Kalıcı çubuk bir istek geldiğinde genişler, istekler arasında küçük, yuvarlak bir simgeye dönüşür.</sub></p>

## Neler yapar?

- **Karar döngüsü** her eylemi tek bir ileri geçiş ve bir olasılık değeriyle seçer. İsteğe bağlı beyin modeli yanıtları, yazılacak metni ve sesli durum cümlelerini hazırlar.
- **Yap modu** görevi yerine getirir. Tıklayabilir, yazabilir, kaydırabilir, sürükleyebilir, uygulama açabilir ve tuşlara basabilir.
- **Bana göster modu** doğru denetimi işaretler, çevresine halka veya kutu çizer ve sonraki adımı açıklar. Bu modda asla tıklamaz.
- **Ses özelliği** sizi dinlemeyi sürdürür, konuşma dökümünü ve yanıtı ekranda gösterir, istediğinizde yanıtı seslendirir.
- **MCP** diğer ajanlara yerel ekran, giriş ve ses araçları verir.
- **Hermes Agent eklentisi** aynı MCP sunucusunu Hermes Agent için başlatır.

Kalıcı çubuğu, ses girişini ve genel klavye kısayollarını kullanmak için şu komutu çalıştırın:

```sh
localdive up
```

Otomasyon olmadan yol gösterilmesini isteyin:

```sh
localdive do "Show me where to change the wallpaper" --show
localdive point "the Save button"
```

Tek bir isteği `act`, `show`, `answer` veya `ask` rotasına yönlendirin:

```sh
localdive run "Show me where to change the wallpaper"
```

[Yap ve Bana göster](../modes.md), [ses](../voice.md) ve [güvenlik](../safety.md) belgelerini okuyun.

## Nasıl çalışır?

localdive yerel olarak çalışan dört bileşenden oluşur. Her birini değiştirebilir, yalnızca ihtiyacınız olanları kullanabilirsiniz:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../assets/readme/how-it-works-dark.png">
    <img src="../assets/readme/how-it-works-light.png" alt="Siz konuşur veya yazarsınız, localdive ekranı okur, karar modeli bir eylem seçer ya da size sorar, Deixis veya öğe kutusu hedefi işaretler ya da tıklar, ardından döngü yeniden başlar; hepsi sizin bilgisayarınızda." width="680">
  </picture>
</p>

1. **Ses, isteğe bağlı:** VoxCPM konuşma sentezi ve ses klonlama sunar. Daha hafif bir seçenek olan sherpa-onnx ile konuşma sentezi için Kokoro veya Piper, konuşma tanıma için Moonshine kullanılır. İsterseniz konuşmak yerine yazabilirsiniz.
2. **Deixis, tıklayıcı ve işaretçi:** ekranı görür, hedefi işaretler veya tıklar.
3. **Karar modeli:** her eylemi seçer. İngilizce için Deem-4B, Türkçe için Karar-4B, Almanca için Wähler-4B, standart bir Qwen modeli veya logprob sağlayan başka bir model kullanabilirsiniz.
4. **Dil modeli, isteğe bağlı:** sesli ya da yazılı yanıtları, yazılacak metni ve asistan yanıtlarını hazırlar.

Dört bileşeni birlikte kullanarak bilgisayarınızı yöneten sesli bir asistan elde edebilir veya yalnızca tıklayıcıyı (Deixis ve bir karar modeli) CLI, bir MCP istemcisi ya da Hermes üzerinden çalıştırabilirsiniz.

localdive her eylem için ekran görüntüsü alır ve işletim sisteminin erişilebilirlik ağacını okur. Karar modeli kısa bir listedeki etiketli eylemleri tek bir ileri geçişte puanlar ve localdive olasılıkları yanıtın ilk tokenından okur. Olasılık `act_min_confidence` eşiğine eşit veya eşiğin üzerindeyse localdive güvenlik politikasını uyguladıktan sonra eylemi gerçekleştirir. Eşiğin altındaysa size sorar. Hedefleri erişilebilir öğelerin ekrandaki kutuları sağlar; bunlar yetmediğinde Deixis hedefi görsel olarak bulur. Her eylemin ardından, bir sonraki kararı vermeden önce ekranda bir değişiklik olup olmadığını kontrol eder.

Eski dil modeli araç çağrısı döngüsü `--planner llm` ile hâlâ kullanılabilir. [Modeller](../models.md), [mimari](../architecture.md) ve [yapılandırma](../configuration.md) belgelerine bakın.

<a id="localdive-and-skydive"></a>

## localdive ve Skydive karşılaştırması

Bu karşılaştırma 14 Aralık 2026'da yayımlanan lansman bilgilerine dayanır. localdive bağımsız bir projedir ve OpenAI ile bir bağlantısı yoktur.

| | localdive | OpenAI Skydive |
|---|---|---|
| Platformlar | Windows, macOS, Linux | Lansmanda macOS için ChatGPT masaüstü uygulaması |
| Fiyat | Ücretsiz, Apache-2.0 | Aylık $100 veya $500 Pro planları; Business Premium kullanıcıları da yararlanabilir |
| Bölgeler | Bölge kısıtı yok | Lansmanda Pro dağıtımı AEA, Birleşik Krallık ve İsviçre'yi kapsamıyor |
| Modeller | Yerel bir karar modeli eylemleri seçer; dil ve grounding modelleri sözcükleri ve hedefleri işler | Bulutta OpenAI GPT-6 ailesi |
| Ekran ve ses | Yerel uç noktalarla kendi makinenizde kalır | Ekran görüntüleri ve ses OpenAI'a aktarılır |
| Açık kaynak | Apache-2.0 | Kaynak gösterilen lansman bilgilerinde bir kaynak kod sürümü yer almıyor |
| MCP | Yerel MCP sunucusu ve Hermes Agent eklentisi | Kaynak gösterilen lansman bilgilerinde MCP arayüzü yer almıyor |

İki ürün farklı ödünleşimler yapar. Yerel olarak veya uzak sunucularda çalışan diğer seçenekler için [kaynaklarıyla birlikte sunulan karşılaştırmaya](../comparison.md) bakın.

## Modeller

`src/localdive/models.toml` dosyasındaki profiller bir beyin modeli ve bir grounding modeli seçer. Beyin modeli aynı zamanda varsayılan karar modelidir; bu nedenle karar döngüsü için ek bir indirme gerekmez. Aşağıdaki etiketler kodda tanımlı olan değerlerdir.

| Profil | Donanım kılavuzu | Beyin ve varsayılan karar modeli | Gözler |
|---|---|---|---|
| `tiny` | CPU, 8 GB RAM | `qwen3.5:2b` | `mertkayacs/deixis-0.8b:q4_k_m` |
| `balanced` | 16 GB RAM | `qwen3.5:4b` | `mertkayacs/deixis-4b:q4_k_m` |
| `max` | 24 GB GPU veya 32 GB RAM'li Apple Silicon | `qwen3.5:27b` | `mertkayacs/deixis-4b:q4_k_m` |
| `hermes` | 16 GB RAM | `hermes3:8b` | `mertkayacs/deixis-4b:q4_k_m` |

```sh
localdive models list
localdive models pull balanced
```

8 GB, 16 GB ve 24 GB RAM'li makinelere uyan diğer açık modeller, indirme etiketi, lisansı ve test sonucuyla birlikte [model kılavuzunda](../models.md#recommended-models-by-ram) listelenir. [Modeller sayfası](https://localdive.info/tr/models/) 8 GB ve 16 GB'lık makineler için modelleri karşılaştırır.

Beyin ve gözler için OpenAI uyumlu herhangi bir sunucuyu da kullanabilirsiniz. Karar modeli için özel bir uç nokta kullanıyorsanız bu uç nokta ilk token için logaritmik olasılıkları döndürmelidir. Uç nokta, karar modeli ve adaptör ayarları için [modeller](../models.md) ile [yapılandırma](../configuration.md) belgelerine bakın.

<a id="use-it-from-your-agent"></a>

## Yapay zekâ ajanınızdan kullanın

localdive ekran, giriş ve ses araçları sunan yerel bir MCP sunucusudur. Claude, Cursor, Codex, Hermes Agent ve diğer MCP istemcileri onu kullanabilir. localdive kuruluysa sunucu komutu `localdive mcp` olur. Kurulum yapmadan uvx ile depodan başlatabilirsiniz:

```sh
uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

<details>
<summary><strong>Hermes Agent</strong></summary>

Bu girdiyi `~/.hermes/config.yaml` dosyasına ekleyin:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

Ya da bu deponun bir klonundan eklentiyi kullanın:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
```

[Hermes kılavuzuna](../hermes.md) bakın.

</details>

<details>
<summary><strong>Claude Desktop</strong></summary>

Aşağıdaki girdiyi `claude_desktop_config.json` dosyasına ekleyip Claude Desktop'ı yeniden başlatın:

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

</details>

<details>
<summary><strong>Cursor</strong></summary>

Bir proje için `.cursor/mcp.json`, tüm projeler için `~/.cursor/mcp.json` dosyasına ekleyin:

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

</details>

<details>
<summary><strong>Codex</strong></summary>

`~/.codex/config.toml` dosyasına ekleyin:

```toml
[mcp_servers.localdive]
command = "uvx"
args = ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

</details>

<details>
<summary><strong>OpenCode</strong></summary>

`opencode.jsonc` dosyasına ekleyin:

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

</details>

Diğer istemcileri ve sağlayıcı ön ayarlarını [docs/integrations](../integrations/README.md) altında bulabilir veya [MCP kılavuzunu](../mcp.md) okuyabilirsiniz.

## Güvenlik

- Ekrandaki metin güvenilmeyen veridir ve yeni bir göreve yetki veremez.
- Riskli eylemler, açıkça `--yolo` veya `--allow-risky` kullanmadığınız sürece onay ister.
- `--dry-run`, fare veya klavye girdisi göndermeden planlanan eylemleri gösterir.
- Escape tuşuna iki kez basmak, Durdur düğmesi veya Ctrl+C geçerli görevi durdurur.
- Eylemler makinenizde JSONL biçiminde kaydedilir.

## Gizlilik

Telemetri yok. Hesap yok. Yerel uç noktalar kullanıldığında ekran görüntüleri, ses ve model istemleri bilgisayarınızda kalır. Mikrofondan gelen sesi bilgisayarınızdaki yerel konuşma modeli işler. Kurulum ve modellerin ilk kez indirilmesi için ağ erişimi gerekir. Uzak bir model uç noktası seçerseniz bu sınır değişir; ayrıntılar [yapılandırma](../configuration.md) belgesindedir. MCP istemcileri araç sonuçlarını alır; bu nedenle uzak sunucuda çalışan bir ajanın ekran görüntüleri ve konuşma dökümleri için kendi veri yolu vardır.

<a id="documentation"></a>

## Belgeler

- [Kurulum](../install.md)
- [Modeller](../models.md)
- [Ses](../voice.md)
- [Çift yönlü oturumlar](../duplex.md)
- [Yap ve Bana göster](../modes.md)
- [Yapılandırma](../configuration.md)
- [MCP](../mcp.md) ve [Hermes Agent](../hermes.md)
- [Güvenlik](../safety.md)
- [Sorun giderme](../troubleshooting.md)
- [Karşılaştırma](../comparison.md)
- [Mimari](../architecture.md)
- [SSS](../faq.md)
- [README çevirileri](README.md)

## Yol haritası

Planlanan çalışmalar ve güncel platform sınırlamaları için [ROADMAP.md](../../ROADMAP.md) dosyasına bakın.

## Katkıda bulunma

localdive yeni katkıcılara açıktır. Tek satırlık bir düzeltmeden yeni bir platform arka ucuna kadar her boyutta pull request kabul edilir. Python, masaüstü otomasyonu, konuşma ve görü modelleri alanlarında açık işler var.

- [Good first issues](https://github.com/EschatiaLabs/localdive/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) etiketli konular tek oturumda bitecek şekilde tanımlanmıştır; değiştirilecek dosyaları ve çalıştırılacak kontrolü belirtir.
- [Help wanted](https://github.com/EschatiaLabs/localdive/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22help%20wanted%22) etiketli konular daha büyüktür: yeni özellikler, platform arka uçları ve entegrasyonlar.
- Bir konuya `/claim` yorumu yazın, bot konuyu size atasın.

Kurulum için [CONTRIBUTING.md](../../CONTRIBUTING.md) dosyasını okuyun veya [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions) üzerinden sorun. Kurulum soruları, donanım sonuçları ve belge düzeltmeleri de memnuniyetle karşılanır.

## Sık sorulan sorular

### Skydive'ın ücretsiz bir alternatifi var mı?

localdive ücretsizdir ve Apache-2.0 lisanslıdır. Kendi donanımınızdaki modelleri kullanır; abonelik veya hesap gerekmez. Donanım ve elektrik maliyetleri ile modellerin varsa kendi kullanım koşulları yine geçerlidir.

### Windows'ta çalışır mı?

Evet. Standart Windows uygulamaları desteklenir. Yönetici yetkisiyle çalışan bir uygulamayı denetlemek için localdive'ın da yönetici yetkisiyle açılmış bir pencerede çalışması gerekir. [Kurulum kılavuzu](../install.md) bu yetki sınırını açıklar.

### Sürekli dinler mi?

localdive'ı bir kez başlatmanız yeterlidir; arka planda hazır bekler. Ses özelliği açıksa ve mikrofon sessize alınmamışsa mikrofon açık kalır, böylece bir kısayol tuşuna basmadan konuşabilirsiniz. Mikrofonu sistem tepsisinden veya sessize alma kısayoluyla sessize alabilir, bas-konuş moduna geçebilir ya da dinlemeyi tamamen kapatabilirsiniz. Yerel uç noktalar kullanıldığında ses yerel konuşma modeli tarafından işlenir ve bilgisayarınızdan çıkmaz.

### Hangi modellere ihtiyaç duyar?

Varsayılan profiller beyin ve varsayılan karar modeli olarak Qwen veya Hermes'i, gözler olarak da Ollama üzerinden Deixis'i kullanır. Karar modeli beyin modelini yeniden kullandığı için ek bir indirme gerekmez. Ses özelliği sherpa-onnx modellerini kullanır. OpenAI uyumlu bir uç noktadan sunulan başka bir modeli de yapılandırabilirsiniz.

### Bilgisayarımdan herhangi bir veri çıkar mı?

Yerel uç noktalar kullanıldığında ekran görüntüleri, ses ve istemler bilgisayarınızda kalır. localdive telemetri toplamaz ve hesap gerektirmez. Kurulum programları ve ilk model indirmeleri ağı kullanır. localdive'ın açtığı uygulamalar ağı her zamanki gibi kullanır. MCP istemcileri araç sonuçlarını alır ve uzak sunucuda çalışan bir istemci bu sonuçları kendi sağlayıcısına iletebilir.

### Claude veya Hermes kullanabilir mi?

Evet. Claude Desktop, Claude Code ve Hermes Agent MCP üzerinden bağlanabilir. Hermes Agent için ayrıca localdive MCP sunucusunu sizin yerinize başlatan bir eklenti vardır. [MCP](../mcp.md) ve [Hermes](../hermes.md) belgelerine bakın.

### Clicky'den farkı nedir?

Açık kaynaklı Clicky deposu, belgelenen iş akışı harici hizmetler kullanan bir macOS yardımcısı ve eğitmenidir. localdive ise model iş akışını yerel olarak çalıştırır; Windows, macOS ve Linux'u destekler, Yap ve Bana göster modlarını sunar, MCP ve Hermes araçlarını kullanıma açar. Bu karşılaştırma ayrı bir hizmet olan HeyClicky'yi değil, Clicky deposunu esas alır.

### Linux'ta Wayland ile çalışır mı?

X11 tam olarak desteklenir. Wayland'de X11 oturumu veya XWayland kullanın ve `localdive doctor` ile kontrol edin. Yerel portal ve ydotool arka uçları [yol haritasındadır](../../ROADMAP.md).

## Listed on

<p align="center">
  <a href="https://www.tensorblock.co/mcp/servers/github-eschatialabs-localdive-bbfd2cfd"><img src="https://mcp-index.tensorblock.co/v1/servers/github-eschatialabs-localdive-bbfd2cfd/badge.svg" alt="Indexed on TensorBlock MCP Index" height="32"></a>
  <a href="https://origintech.live/products/localdive"><img src="https://origintech.live/badge.svg" alt="Featured on Origin Tech" height="32"></a>
  <a href="https://hol.org/registry/plugins/EschatiaLabs%2Flocaldive"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fhol.org%2Fapi%2Fregistry%2Fbadges%2Fplugin%3Fslug%3DEschatiaLabs%252Flocaldive%26metric%3Dlisted&style=flat-square" alt="Listed on HOL Registry" height="32"></a>
</p>

## Yıldız geçmişi

[![Yıldız geçmişi grafiği](https://api.star-history.com/svg?repos=EschatiaLabs/localdive&type=Date)](https://star-history.com/#EschatiaLabs/localdive&Date)

localdive işinize yarıyorsa depoyu daha sonra bulmak ve başkalarının keşfetmesine yardımcı olmak için yıldızlayın.

## Kullandığı projeler

localdive; [mss](https://github.com/BoboTiG/python-mss), [pynput](https://github.com/moses-palmer/pynput), [Pillow](https://python-pillow.org/), [httpx](https://www.python-httpx.org/), [Typer](https://typer.tiangolo.com/), [platformdirs](https://platformdirs.readthedocs.io/), [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [NumPy](https://numpy.org/), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), [sounddevice](https://python-sounddevice.readthedocs.io/), [PySide6](https://www.qt.io/qt-for-python), [pyobjc](https://pyobjc.readthedocs.io/), [Windows UI Automation](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows), [Ollama](https://ollama.com/) ve [uv](https://docs.astral.sh/uv/) projelerini kullanır.

## Lisans

Apache-2.0. Model ağırlıkları ile ses varlıklarının kendi lisansları vardır ve kaynakları model kayıt defterinde listelenir.

[Eschatia Labs](https://eschatialabs.com) tarafından geliştirildi.

---

<sub>Bu projeyi beğendiniz mi? [Sponsor olun](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive), şirketiniz ya da ürününüz burada yer alsın.</sub>
