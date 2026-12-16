<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../brand/png/localdive-banner-dark.png">
    <img src="../brand/png/localdive-banner.png" alt="localdive: bilgisayarınızla konuşun. Sizi dinler, yanıtlar ve işi yapar." width="1280">
  </picture>
</p>

<h1 align="center">localdive</h1>

<p align="center"><strong>OpenAI Skydive'ın tamamen yerel, ücretsiz ve açık kaynak alternatifi.</strong></p>

<p align="center">Bilgisayarınızla konuşun. Kendi makinenizde çalışan yerel modellerle sizi dinler, yanıtlar ve işi yapar.</p>

<!-- mcp-name: io.github.EschatiaLabs/localdive -->
<p align="center">
  <a href="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml"><img src="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.apache.org/licenses/LICENSE-2.0"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="Lisans"></a>
  <img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776ab" alt="Python 3.11, 3.12 ve 3.13">
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows%20%7C%20Linux-176b58" alt="macOS, Windows ve Linux">
  <a href="https://www.npmjs.com/package/localdive"><img src="https://img.shields.io/npm/v/localdive?label=npm" alt="npm sürümü"></a>
  <a href="https://github.com/EschatiaLabs/localdive/stargazers"><img src="https://img.shields.io/github/stars/EschatiaLabs/localdive?style=flat" alt="Yıldızlar"></a>
  <a href="https://github.com/EschatiaLabs/localdive/discussions"><img src="https://img.shields.io/badge/GitHub-Discussions-blue" alt="Tartışmalar"></a>
  <a href="https://localdive.mertkayacs.com"><img src="https://img.shields.io/badge/site-localdive.mertkayacs.com-176b58" alt="Site"></a>
</p>

<p align="center">
  <a href="../../README.md">English</a>&nbsp;&nbsp;
  <a href="README.tr.md"><strong>Türkçe</strong></a>&nbsp;&nbsp;
  <a href="README.de.md">Deutsch</a>&nbsp;&nbsp;
  <a href="README.es.md">Español</a>&nbsp;&nbsp;
  <a href="README.fr.md">Français</a>&nbsp;&nbsp;
  <a href="README.pt-BR.md">Português (Brasil)</a>&nbsp;&nbsp;
  <a href="README.ar.md">العربية</a>&nbsp;&nbsp;
  <a href="README.sw.md">Kiswahili</a>&nbsp;&nbsp;
  <a href="README.hi.md">हिन्दी</a>&nbsp;&nbsp;
  <a href="README.bn.md">বাংলা</a>&nbsp;&nbsp;
  <a href="README.zh-CN.md">简体中文</a>&nbsp;&nbsp;
  <a href="README.ja.md">日本語</a>&nbsp;&nbsp;
  <a href="README.ko.md">한국어</a>&nbsp;&nbsp;
  <a href="README.md"><strong>Tüm diller</strong></a>
</p>

<p align="center">
  <a href="#hızlı-başlangıç">Kurulum</a>&nbsp;&nbsp;
  <a href="#demo">Demo</a>&nbsp;&nbsp;
  <a href="../duplex.md">Çift yönlü ses</a>&nbsp;&nbsp;
  <a href="#nasıl-çalışır">Nasıl çalışır?</a>&nbsp;&nbsp;
  <a href="#modeller">Modeller</a>&nbsp;&nbsp;
  <a href="../modes.md">Modlar</a>&nbsp;&nbsp;
  <a href="#sık-sorulan-sorular">SSS</a>&nbsp;&nbsp;
  <a href="../../CONTRIBUTING.md">Katkıda bulunun</a>
</p>

> Bize destek olmak ister misiniz? Sponsorluk için: **[founders@eschatialabs.com](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive)**. GPU sponsorluklarını da kabul ediyoruz.

<a id="demo"></a>

## Demo

<p align="center">
  <a href="https://localdive.mertkayacs.com/tr/">
    <img src="https://raw.githubusercontent.com/EschatiaLabs/localdive/media/demo/v2/tr.webp" alt="Yanıtı kesme, temayı değiştirme, istek yazma ve sessize alma adımlarını gösteren gerçek localdive arayüzü" width="1200">
  </a>
</p>
<p align="center"><sub>Gerçek arayüz, senaryolu oturum. <a href="https://localdive.mertkayacs.com/tr/">Anlatımlı demoyu izleyin.</a></sub></p>

## Hızlı başlangıç

Varsayılan model profilleri için [Ollama](https://ollama.com) 0.12.11 veya daha yeni bir sürümü kurup başlatın. Karar modeli ilk token logproblarını okur. Ardından localdive'ı kurun.

Her işletim sisteminde en kolay başlangıç npm'dir. [Node.js](https://nodejs.org) 18 veya üzeri ve `PATH` üzerinde [uv](https://docs.astral.sh/uv/getting-started/installation/) ya da pipx gerekir:

```sh
npx localdive
```

`localdive` komutunu kalıcı olarak kullanmak için sistem genelinde kurun:

```sh
npm install -g localdive
```

`npx localdive` ve `npm install -g localdive`, localdive'ın npm sürümünü gerektirir. Yayımlanana kadar aşağıdaki Homebrew, Scoop, uv veya pipx komutlarını kullanın.

### macOS

```sh
brew install eschatialabs/tap/localdive
```

Node.js varsa bunun yerine `npx localdive` ya da `npm install -g localdive` çalıştırın.

### Windows

```powershell
scoop bucket add eschatialabs https://github.com/EschatiaLabs/scoop-bucket
scoop install localdive
```

Node.js varsa bunun yerine `npx localdive` ya da `npm install -g localdive` çalıştırın.

### Linux

```sh
brew install eschatialabs/tap/localdive
```

Node.js varsa bunun yerine `npx localdive` ya da `npm install -g localdive` çalıştırın.

Debian veya Ubuntu'da ses ve Qt kitaplıkları eksikse kurun:

```sh
sudo apt install libportaudio2 libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0
```

X11 oturumu kullanın. Wayland'de bu sürümde giriş ve ekran yakalama sınırlıdır.

### Her işletim sistemi (npm, pnpm, Bun)

Node.js 18 veya daha yeni bir sürüm ile `PATH` üzerinde uv ya da pipx gerekir. İkisi de yoksa başlatıcı uv kurulum sayfasının bağlantısını gösterir.

npm ile bir kez çalıştırın ya da sistem genelinde kurun:

```sh
npx localdive
npm install -g localdive
```

pnpm ile bir kez çalıştırın ya da sistem genelinde kurun:

```sh
pnpm dlx localdive
pnpm add -g localdive
```

Bun ile:

```sh
bunx localdive
```

### Kaynaktan

uv ile:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

pipx ile:

```sh
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

Önerilen profili inceleyin ve model indirmelerini onaylayın:

```sh
localdive setup
```

Asistanı bir kez başlatın:

```sh
localdive up
```

Oturum açılışında başlatmayı tepsi veya menü çubuğundan etkinleştirin ya da şu komutu çalıştırın:

```sh
localdive autostart enable
```

Skydive gibi arka planda çalışmayı ve dinlemeyi sürdürür. Çubuğu kapatmak yalnızca gizler. Tepsi veya menü çubuğu simgesinden yeniden gösterebilir, mikrofonu sessize alabilir, sesli yanıtları açıp kapatabilir, oturum açılışında başlatmayı etkinleştirebilir ya da uygulamadan çıkabilirsiniz.

Ardından bir görev deneyin:

```sh
localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"
```

İşletim sistemi izinleri, X11 ve Wayland notları ile kurucu seçenekleri için [kurulum kılavuzunu](../install.md) okuyun.

## Bilgisayarınızla konuşun

`localdive up` komutunu bir kez çalıştırıp konuşun. localdive arka planda hazır kalır; düşünürken, yanıt verirken ve çalışırken sizi dinlemeyi sürdürür. İstediğiniz an sessize alabilirsiniz.

- **Hazır kalır.** Tepsi veya menü çubuğu simgesi localdive'a hızlı erişim sağlar. Her oturum açışınızda hazır olmasını istiyorsanız Oturum açılışında başlat seçeneğini etkinleştirin.
- **Dinlemeyi sürdürür.** Mikrofon açıkken yüzen çubuk söylediklerinizi anlık olarak gösterir ve yanıtı ekrana yazar.
- **Yanıtlar ekranda görünür, ses isteğe bağlıdır.** Yanıtı çubuktan okuyabilir veya hoparlörü açıp cümle cümle dinleyebilirsiniz.
- **Sözünü kesebilirsiniz.** Konuşurken ya da çalışırken konuştuğunuzda durur. Görevi iptal etmek için "dur" deyin.
- **Düzeltebilirsiniz.** Görev sürerken yeni bir talimat verirseniz eski görevi bırakır ve düzeltmenizi bağlam olarak kullanır.
- **İsterseniz yazabilirsiniz.** Aynı alan yazılı istekleri de kabul eder.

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
<p align="center"><sub>Yerleşik FakeSession ile oluşturuldu. Kalıcı çubuk bir istek geldiğinde genişler ve isteklerin arasında küçük bir boşta simgesine dönüşür.</sub></p>

## Neler yapar?

- **Karar döngüsü** her eylemi tek bir ileri geçiş ve olasılık değeriyle seçer. İsteğe bağlı beyin modeli yanıtları, yazılacak metni ve sesli durum cümlelerini hazırlar.
- **Yap modu** görevi yerine getirir. Tıklayabilir, yazabilir, kaydırabilir, sürükleyebilir, uygulama açabilir ve tuşlara basabilir.
- **Bana göster modu** doğru denetimi işaretler, çevresine halka veya kutu çizer ve sonraki adımı açıklar. Bu modda tıklamaz.
- **Ses** sizi dinlemeyi sürdürür, konuşma dökümünü ve yanıtı ekranda gösterir, istediğinizde yanıtı seslendirir.
- **MCP** diğer ajanlara yerel ekran, giriş ve ses araçları verir.
- **Hermes Agent eklentisi** aynı araçları yerel bir eklenti üzerinden sunar.

Uzun süre çalışan arayüzü, ses girişini ve genel kısayolları göstermek için:

```sh
localdive up
```

Otomasyon olmadan yardım isteyin:

```sh
localdive do "Show me where to change the wallpaper" --show
localdive point "the Save button"
```

Bir isteği `act`, `show`, `answer` veya `ask` rotasına yönlendirin:

```sh
localdive run "Show me where to change the wallpaper"
```

[Yap ve Bana göster](../modes.md), [ses](../voice.md) ve [güvenlik](../safety.md) belgelerini okuyun.

## Nasıl çalışır?

localdive dört yerel parçadan oluşur. Her parça değiştirilebilir; istediğiniz alt kümeyi kullanabilirsiniz:

1. **Ses, isteğe bağlı:** VoxCPM konuşma ve ses klonlama sağlar. Daha hafif sherpa-onnx yolu konuşmak için Kokoro veya Piper, dinlemek için Moonshine kullanır. Bunun yerine yazabilirsiniz.
2. **Deixis, tıklayıcı ve işaretçi:** ekranı görür, hedefi işaretler veya tıklar.
3. **Karar modeli:** her eylemi seçer. İngilizce için Deem-4B, Türkçe için Karar-4B, Almanca için Wähler-4B, standart bir Qwen modeli veya logprob sağlayan başka bir model kullanabilirsiniz.
4. **Dil modeli, isteğe bağlı:** sesli ya da yazılı yanıtları, yazılacak metni ve asistan yanıtlarını hazırlar.

Dört parçayı birlikte kullanarak bilgisayarınızı yöneten sesli bir asistan elde edebilir veya yalnızca tıklayıcıyı (Deixis ve karar modeli) CLI, MCP istemcisi ya da Hermes üzerinden çalıştırabilirsiniz.

localdive her eylemde ekranı yakalar ve işletim sisteminin erişilebilirlik ağacını okur. Karar modeli etiketlenmiş kısa bir eylem listesini tek ileri geçişte puanlar; localdive olasılıkları ilk yanıt tokenından okur. Değer `act_min_confidence` eşiğine eşit veya üstündeyse güvenlik politikasından sonra eylemi uygular. Eşiğin altındaysa size sorar. Erişilebilir öğe kutuları hedefleri belirler; görsel yedek olarak Deixis kullanılır. localdive her eylemden sonra sonraki karardan önce ekranın değişip değişmediğini denetler.

Eski dil modeli araç çağrısı döngüsü `--planner llm` ile kullanılabilir. [Modeller](../models.md), [mimari](../architecture.md) ve [yapılandırma](../configuration.md) belgelerine bakın.

## localdive ve Skydive

Bu karşılaştırma 14 Aralık 2026'da yayımlanan lansman bilgilerine dayanır. localdive bağımsız bir projedir ve OpenAI ile bağlantısı yoktur.

| | localdive | OpenAI Skydive |
|---|---|---|
| Platformlar | Windows, macOS, Linux | Lansmanda macOS için ChatGPT masaüstü uygulaması |
| Fiyat | Ücretsiz, Apache-2.0 | Aylık $100 veya $500 Pro planları; Business Premium kullanıcıları da yararlanabilir |
| Bölgeler | Bölge kısıtı yok | Lansmanda Pro dağıtımı AEA, Birleşik Krallık ve İsviçre'yi kapsamıyor |
| Modeller | Yerel bir karar modeli eylemleri seçer; dil ve grounding modelleri sözcükleri ve hedefleri işler | Bulutta OpenAI GPT-6 ailesi |
| Ekran ve ses | Yerel uç noktalarla kendi makinenizde kalır | Ekran görüntüleri ve ses OpenAI'a aktarılır |
| Açık kaynak | Apache-2.0 | Kaynak gösterilen lansman bilgilerinde bir kaynak kod sürümü yer almıyor |
| MCP | Yerel MCP sunucusu ve Hermes Agent eklentisi | Kaynak gösterilen lansman bilgilerinde MCP arayüzü yer almıyor |

Ürünler farklı tercihler yapar. Diğer yerel ve barındırılan alternatifler için [kaynaklı karşılaştırmaya](../comparison.md) bakın.

## Modeller

`src/localdive/models.toml` içindeki profiller bir beyin modeli ile grounding modelini seçer. Beyin modeli aynı zamanda varsayılan karar modelidir; karar döngüsü için ek bir indirme gerekmez. Aşağıdaki etiketler kodda gönderilen değerlerdir.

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

Beyin ve gözleri OpenAI uyumlu herhangi bir sunucuya da bağlayabilirsiniz. Özel karar uç noktası ilk token logproblarını döndürmelidir. Uç nokta, karar modeli ve adaptör ayarları için [modeller](../models.md) ile [yapılandırma](../configuration.md) belgelerine bakın.

## Ajanınızdan kullanın

MCP'yi kaynak deposundan şu komutla başlatın:

```sh
uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

Mevcut bir kurulum doğrudan `localdive mcp` çalıştırabilir.

### Hermes Agent

Bu girdiyi `~/.hermes/config.yaml` dosyasına ekleyin:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

Yerel eklenti bu deponun bir klonundan kullanılabilir:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
```

[Hermes kılavuzuna](../hermes.md) bakın.

### Claude Desktop

Aşağıdaki girdiyi `claude_desktop_config.json` ile birleştirip Claude Desktop'ı yeniden başlatın:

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

### Codex

`~/.codex/config.toml` dosyasına ekleyin:

```toml
[mcp_servers.localdive]
command = "uvx"
args = ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

### OpenCode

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

Diğer istemcileri ve sağlayıcı ön ayarlarını [docs/integrations](../integrations/README.md) altında bulabilir veya [MCP kılavuzunu](../mcp.md) okuyabilirsiniz.

## Güvenlik

- Ekrandaki metin güvenilmeyen veridir ve yeni bir göreve yetki veremez.
- Riskli eylemler, açıkça `--yolo` veya `--allow-risky` kullanmadığınız sürece onay ister.
- `--dry-run`, fare veya klavye girdisi göndermeden planlanan eylemleri gösterir.
- Escape'e iki kez basmak, Durdur düğmesi veya Ctrl+C geçerli görevi durdurur.
- Eylemler makinenizde JSONL biçiminde kaydedilir.

## Gizlilik

Telemetri ve hesap yoktur. Yerel uç noktalar kullanıldığında ekran görüntüleri, ses ve model istemleri bilgisayarınızda kalır. Mikrofon sesi yerel konuşma modeli tarafından makinenizde işlenir. Kurulum ve ilk model indirmeleri ağ erişimi ister. Uzak model uç noktası seçmek bu sınırı değiştirir; ayrıntılar [yapılandırma](../configuration.md) belgesindedir. MCP istemcileri araç sonuçlarını alır; barındırılan bir ajanın ekran görüntüleri ve konuşma dökümleri için kendi veri yolu vardır.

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

[CONTRIBUTING.md](../../CONTRIBUTING.md) dosyasını okuyun, [good first issues](https://github.com/EschatiaLabs/localdive/labels/good%20first%20issue) etiketli konulara göz atın veya [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions) üzerinden katılın. Kurulum soruları, donanım sonuçları ve belge düzeltmeleri değerlidir.

## Sık sorulan sorular

### Skydive'ın ücretsiz bir alternatifi var mı?

localdive ücretsizdir ve Apache-2.0 lisansına sahiptir. Abonelik ya da hesap istemeden kendi donanımınızdaki modelleri kullanır. Donanımınız, elektrik tüketimi ve ayrı model koşulları yine geçerlidir.

### Windows'ta çalışır mı?

Evet. Standart Windows uygulamaları desteklenir. Yükseltilmiş yetkiyle çalışan bir uygulamayı denetlemek için localdive da yükseltilmiş bir pencerede çalışmalıdır. [Kurulum kılavuzu](../install.md) izin sınırını açıklar.

### Sürekli dinler mi?

localdive bir kez başlar ve arka planda hazır kalır. Ses açık ve mikrofon sessizde değilken kısayola gerek kalmadan konuşabilmeniz için mikrofon açık kalır. Tepsiden veya sessize alma kısayoluyla mikrofonu kapatabilir, bas-konuş moduna geçebilir ya da dinlemeyi kapatabilirsiniz. Yerel uç noktalar kullanıldığında ses yerel konuşma modeli tarafından işlenir ve makinenizden çıkmaz.

### Hangi modellere ihtiyaç duyar?

Varsayılan profiller beyin ve varsayılan karar modeli olarak Qwen veya Hermes, göz olarak Ollama üzerinden Deixis kullanır. Karar modeli beyin modelini yeniden kullandığı için ek indirme gerekmez. Ses özelliği sherpa-onnx modellerini kullanır. OpenAI uyumlu bir uç noktadan sunulan başka bir modeli de yapılandırabilirsiniz.

### Bilgisayarımdan herhangi bir veri çıkar mı?

Yerel uç noktalar kullanıldığında ekran görüntüleri, ses ve istemler bilgisayarınızda kalır. localdive telemetri içermez ve hesap istemez. Kurucular ile ilk model indirmeleri ağı kullanır. localdive'ın açtığı uygulamalar kendi ağ davranışlarını sürdürür. MCP istemcileri araç sonuçlarını alır; barındırılan bir istemci bunları kendi sağlayıcısına iletebilir.

### Claude veya Hermes kullanabilir mi?

Evet. Claude Desktop, Claude Code ve Hermes Agent MCP üzerinden bağlanabilir. Hermes Agent ayrıca 12 araçlı yerel bir eklentiye sahiptir. [MCP](../mcp.md) ve [Hermes](../hermes.md) belgelerine bakın.

### Clicky'den farkı nedir?

Açık kaynak Clicky deposu, belgelenen işlem hattında dış hizmetler kullanan bir macOS yardımcısı ve eğitmenidir. localdive model işlem hattını yerel olarak çalıştırır, Windows, macOS ve Linux'u destekler, Yap ve Bana göster modlarını sunar, MCP ve Hermes araçlarını açar. Bu karşılaştırma ayrı HeyClicky hizmetini değil, Clicky deposunu ele alır.

### Linux'ta Wayland ile çalışır mı?

X11 tam olarak desteklenir. Wayland'de X11 oturumu veya XWayland kullanın ve `localdive doctor` çalıştırın. Yerel portal ve ydotool arka uçları [yol haritasındadır](../../ROADMAP.md).

## Yıldız geçmişi

[![Yıldız geçmişi grafiği](https://api.star-history.com/svg?repos=EschatiaLabs/localdive&type=Date)](https://star-history.com/#EschatiaLabs/localdive&Date)

## Katkıda bulunanlar

[![Katkıda bulunanlar](https://contrib.rocks/image?repo=EschatiaLabs/localdive)](https://github.com/EschatiaLabs/localdive/graphs/contributors)

localdive işinize yarıyorsa depoyu daha sonra bulmak ve başkalarının keşfetmesine yardımcı olmak için yıldızlayın.

## Kullandığı projeler

localdive; [mss](https://github.com/BoboTiG/python-mss), [pynput](https://github.com/moses-palmer/pynput), [Pillow](https://python-pillow.org/), [httpx](https://www.python-httpx.org/), [Typer](https://typer.tiangolo.com/), [platformdirs](https://platformdirs.readthedocs.io/), [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [NumPy](https://numpy.org/), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), [sounddevice](https://python-sounddevice.readthedocs.io/), [PySide6](https://www.qt.io/qt-for-python), [pyobjc](https://pyobjc.readthedocs.io/), [Windows UI Automation](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows), [Ollama](https://ollama.com/) ve [uv](https://docs.astral.sh/uv/) projelerini kullanır.

## Lisans

Apache-2.0. Model ağırlıkları ile ses varlıklarının kendi lisansları vardır ve kaynakları model kayıt defterinde listelenir.

[Eschatia Labs](https://eschatialabs.com) tarafından geliştirildi.

---

<sub>Bu projeyi beğendiniz mi? [Sponsor olun](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive), şirketiniz ya da ürününüz burada yer alsın.</sub>
