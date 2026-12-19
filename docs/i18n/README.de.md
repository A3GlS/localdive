<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../brand/svg/localdive-logo-on-dark.svg">
    <img src="../brand/svg/localdive-logo-on-light.svg" alt="localdive" width="260">
  </picture>
</p>

<h1 align="center">Sprechen Sie mit Ihrem Computer. Er erledigt die Aufgabe.</h1>

<p align="center">
  <b>Die vollständig lokale, kostenlose Open-Source-Alternative zu OpenAI Skydive.</b><br>
  Lokale Modelle auf Ihrem eigenen Rechner hören zu, antworten und erledigen die Aufgabe.
</p>

<!-- mcp-name: io.github.EschatiaLabs/localdive -->

<p align="center">
  <a href="https://www.npmjs.com/package/localdive"><img alt="npm-Version" src="https://img.shields.io/npm/v/localdive?style=flat-square&logo=npm&label=npm&color=176B58"></a>
  <a href="../../LICENSE"><img alt="Lizenz" src="https://img.shields.io/badge/license-Apache--2.0-14231E?style=flat-square"></a>
  <a href="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/EschatiaLabs/localdive/ci.yml?branch=main&style=flat-square&label=CI"></a>
  <img alt="macOS, Windows und Linux" src="https://img.shields.io/badge/macOS%20%7C%20Windows%20%7C%20Linux-14231E?style=flat-square">
  <img alt="Python 3.11, 3.12 und 3.13" src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-14231E?style=flat-square">
  <a href="https://github.com/EschatiaLabs/localdive"><img alt="Sterne" src="https://img.shields.io/github/stars/EschatiaLabs/localdive?style=flat-square&logo=github&color=8A6D3B"></a>
  <a href="https://github.com/EschatiaLabs/localdive/discussions"><img alt="Diskussionen" src="https://img.shields.io/badge/Discussions-14231E?style=flat-square"></a>
</p>

<p align="center">
  <a href="#schnellstart"><img alt="Install" src="https://img.shields.io/badge/Install-176B58?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cGF0aCBkPSJNMTIgMjJWMTIiLz48cGF0aCBkPSJtMTYgMTcgMiAyIDQtNCIvPjxwYXRoIGQ9Ik0yMSAxMS4xMjdWOGEyIDIgMCAwIDAtMS0xLjczbC03LTRhMiAyIDAgMCAwLTIgMGwtNyA0QTIgMiAwIDAgMCAzIDh2OGEyIDIgMCAwIDAgMSAxLjcyOWw3IDRhMiAyIDAgMCAwIDIgLjAwMWwxLjMyLS43NTMiLz48cGF0aCBkPSJNMy4yOSA3IDEyIDEybDguNzEtNSIvPjxwYXRoIGQ9Im03LjUgNC4yNyA4Ljk5NyA1LjE0OCIvPjwvZz48L3N2Zz4%3D&logoColor=white"></a>
  <a href="https://localdive.mertkayacs.com/de/?utm_source=github&utm_medium=readme&utm_campaign=localdive-repo&utm_content=demo-badge-de#demo-title"><img alt="Demo" src="https://img.shields.io/badge/Demo-176B58?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48cGF0aCBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIiBkPSJNNSA1YTIgMiAwIDAgMSAzLjAwOC0xLjcyOGwxMS45OTcgNi45OThhMiAyIDAgMCAxIC4wMDMgMy40NThsLTEyIDdBMiAyIDAgMCAxIDUgMTl6Ii8%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="#dokumentation"><img alt="Docs" src="https://img.shields.io/badge/Docs-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48cGF0aCBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIiBkPSJNMTIgNXYxNm04LjAwMS0yQTIgMiAwIDAgMCAyMiAxN1Y1YTIgMiAwIDAgMC0xLjk5OS0yTDE2IDMuMDAyQTUgNSAwIDAgMCAxMiA1YTUgNSAwIDAgMC00LTJINGEyIDIgMCAwIDAtMiAydjEyYTIgMiAwIDAgMCAxLjk5OSAySDhhNSA1IDAgMCAxIDQgMmE1IDUgMCAwIDEgNC0yeiIvPjwvc3ZnPg%3D%3D&logoColor=white"></a>
  <a href="https://localdive.mertkayacs.com/de/?utm_source=github&utm_medium=readme&utm_campaign=localdive-repo&utm_content=website-badge-de"><img alt="Website" src="https://img.shields.io/badge/Website-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48Y2lyY2xlIGN4PSIxMiIgY3k9IjEyIiByPSIxMCIvPjxwYXRoIGQ9Ik0xMiAyYTE0LjUgMTQuNSAwIDAgMCAwIDIwYTE0LjUgMTQuNSAwIDAgMCAwLTIwTTIgMTJoMjAiLz48L2c%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="https://www.npmjs.com/package/localdive"><img alt="npm" src="https://img.shields.io/badge/npm-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cGF0aCBkPSJNMTEgMjEuNzNhMiAyIDAgMCAwIDIgMGw3LTRBMiAyIDAgMCAwIDIxIDE2VjhhMiAyIDAgMCAwLTEtMS43M2wtNy00YTIgMiAwIDAgMC0yIDBsLTcgNEEyIDIgMCAwIDAgMyA4djhhMiAyIDAgMCAwIDEgMS43M3oiLz48cGF0aCBkPSJNMTIgMjJWMTIiLz48cG9seWxpbmUgcG9pbnRzPSIzLjI5IDcgMTIgMTIgMjAuNzEgNyIvPjxwYXRoIGQ9Im03LjUgNC4yNyA5IDUuMTUiLz48L2c%2BPC9zdmc%2B&logoColor=white"></a>
  <a href="https://registry.modelcontextprotocol.io/?q=io.github.EschatiaLabs/localdive"><img alt="MCP Registry" src="https://img.shields.io/badge/MCP%20Registry-14231E?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgd2lkdGg9IjI0IiBoZWlnaHQ9IjI0Ij48ZyBmaWxsPSJub25lIiBzdHJva2U9IiNmZmZmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgc3Ryb2tlLXdpZHRoPSIyIj48cmVjdCB3aWR0aD0iMjAiIGhlaWdodD0iOCIgeD0iMiIgeT0iMiIgcng9IjIiIHJ5PSIyIi8%2BPHJlY3Qgd2lkdGg9IjIwIiBoZWlnaHQ9IjgiIHg9IjIiIHk9IjE0IiByeD0iMiIgcnk9IjIiLz48cGF0aCBkPSJNNiA2aC4wMU02IDE4aC4wMSIvPjwvZz48L3N2Zz4%3D&logoColor=white"></a>
</p>

<a id="demo"></a>

<p align="center">
  <a href="https://localdive.mertkayacs.com/media/localdive-demo-v5-de.mp4">
    <img src="https://raw.githubusercontent.com/EschatiaLabs/localdive/media/demo/v5/de.webp" alt="Echte localdive-Oberfläche mit unterbrochener Antwort, Themenwechsel, Texteingabe und Stummschaltung" width="1200">
  </a>
</p>
<p align="center"><sub>Echte Oberfläche, geskriptete Sitzung.</sub></p>

<div align="center">
<details>
<summary><b>Demo mit Sprecher ansehen</b></summary>

https://github.com/user-attachments/assets/188d2115-bb55-44c1-8296-32d19592f8a0

</details>
</div>

<a id="contributors"></a>
<p align="center"><a href="https://github.com/EschatiaLabs/localdive/graphs/contributors"><img src="https://contrib.rocks/image?repo=EschatiaLabs/localdive&columns=7" alt="Mitwirkende"></a></p>

<p align="center"><sub>
<a href="../../README.md">English</a>&nbsp;·&nbsp;<a href="README.tr.md">Türkçe</a>&nbsp;·&nbsp;<a href="README.de.md"><strong>Deutsch</strong></a>&nbsp;·&nbsp;<a href="README.es.md">Español</a>&nbsp;·&nbsp;<a href="README.fr.md">Français</a>&nbsp;·&nbsp;<a href="README.pt-BR.md">Português (Brasil)</a>&nbsp;·&nbsp;<a href="README.ar.md">العربية</a>&nbsp;·&nbsp;<a href="README.sw.md">Kiswahili</a>&nbsp;·&nbsp;<a href="README.hi.md">हिन्दी</a>&nbsp;·&nbsp;<a href="README.bn.md">বাংলা</a>&nbsp;·&nbsp;<a href="README.zh-CN.md">简体中文</a>&nbsp;·&nbsp;<a href="README.ja.md">日本語</a>&nbsp;·&nbsp;<a href="README.ko.md">한국어</a>&nbsp;·&nbsp;<a href="README.md"><strong>Alle Sprachen</strong></a>
</sub></p>

> Sie möchten uns unterstützen? Sponsoring-Anfragen an: **[founders@eschatialabs.com](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive)**. Wir freuen uns auch über GPU-Sponsoring.

## Schnellstart

Installieren und starten Sie [Ollama](https://ollama.com) 0.12.11 oder neuer für die Standardprofile. Das Entscheidungsmodell liest die Logprobs des ersten Tokens. Installieren Sie danach localdive.

Am einfachsten starten Sie auf jedem System mit npm. Dafür brauchen Sie [Node.js](https://nodejs.org) 18 oder neuer und [uv](https://docs.astral.sh/uv/getting-started/installation/) oder pipx im `PATH`:

```sh
npx localdive
```

Um den Befehl `localdive` dauerhaft zu behalten, installieren Sie es global:

```sh
npm install -g localdive
```

### macOS

```sh
brew install eschatialabs/tap/localdive
```

Mit Node.js können Sie stattdessen `npx localdive` oder `npm install -g localdive` ausführen.

### Windows

```powershell
scoop bucket add eschatialabs https://github.com/EschatiaLabs/scoop-bucket
scoop install localdive
```

Mit Node.js können Sie stattdessen `npx localdive` oder `npm install -g localdive` ausführen.

### Linux

```sh
brew install eschatialabs/tap/localdive
```

Mit Node.js können Sie stattdessen `npx localdive` oder `npm install -g localdive` ausführen.

Unter Debian oder Ubuntu installieren Sie fehlende Audio- und Qt-Bibliotheken:

```sh
sudo apt install libportaudio2 libegl1 libgl1 libxkbcommon-x11-0 libxcb-cursor0
```

Verwenden Sie eine X11-Sitzung. Unter Wayland sind Eingabe und Aufnahme in diesem Release eingeschränkt.

### Jedes Betriebssystem (npm, pnpm, Bun)

Sie benötigen Node.js 18 oder neuer sowie uv oder pipx im `PATH`. Fehlen beide, verweist der Starter auf die Installationsseite von uv.

Mit npm einmal ausführen oder global installieren:

```sh
npx localdive
npm install -g localdive
```

Mit pnpm einmal ausführen oder global installieren:

```sh
pnpm dlx localdive
pnpm add -g localdive
```

Mit Bun:

```sh
bunx localdive
```

### Aus dem Quellcode

Mit uv:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

Mit pipx:

```sh
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

Prüfen Sie das empfohlene Profil und bestätigen Sie die Modelldownloads:

```sh
localdive setup
```

Starten Sie den Assistenten einmal:

```sh
localdive up
```

Aktivieren Sie den Start bei der Anmeldung im Infobereich oder in der Menüleiste, oder führen Sie Folgendes aus:

```sh
localdive autostart enable
```

Wie Skydive läuft er im Hintergrund weiter und hört zu. Das Schließen der Leiste blendet sie nur aus. Über das Symbol im Infobereich oder in der Menüleiste können Sie die Leiste wieder anzeigen, das Mikrofon stummschalten, Sprachantworten ein- oder ausschalten, den Start bei der Anmeldung aktivieren oder localdive beenden.

Probieren Sie anschließend eine Aufgabe aus:

```sh
localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"
```

Der [Installationsleitfaden](../install.md) beschreibt Betriebssystemberechtigungen, Hinweise zu X11 und Wayland sowie die Optionen der Installationsprogramme.

## Sprechen Sie mit Ihrem Computer

Starten Sie `localdive up` einmal und sprechen Sie. localdive bleibt im Hintergrund bereit und hört auch beim Denken, Antworten und Arbeiten weiter zu. Sie können das Mikrofon jederzeit stummschalten.

- **Bleibt bereit.** Das Symbol im Infobereich oder in der Menüleiste hält localdive griffbereit. Aktivieren Sie Start bei der Anmeldung, wenn localdive nach jeder Anmeldung bereit sein soll.
- **Hört weiter zu.** Solange das Mikrofon offen ist, zeigt eine schwebende Leiste Ihre Worte während des Sprechens und schreibt die Antwort auf den Bildschirm.
- **Antworten erscheinen auf dem Bildschirm, Sprache ist optional.** Lesen Sie die Antwort in der Leiste oder schalten Sie den Lautsprecher ein, um sie Satz für Satz zu hören.
- **Lässt sich unterbrechen.** Sprechen Sie, während localdive spricht oder arbeitet. Es hält dann an. Mit „Stopp“ brechen Sie eine Aufgabe ab.
- **Lässt sich korrigieren.** Eine neue Anweisung während einer Aufgabe verwirft die bisherige Aufgabe und übernimmt Ihre Korrektur als Kontext.
- **Nimmt auch Texteingaben an.** Dasselbe Feld verarbeitet eine getippte Anfrage.

Über Lautsprecher kann localdive die eigene Stimme hören. Kopfhörer funktionieren am besten. Die Einstellungen stehen unter [Duplex-Sitzungen](../duplex.md) und [Sprache](../voice.md).

<table>
  <tr>
    <td width="50%"><img src="../assets/overlay/overlay-light-listening@2x.png" alt="Zuhörleiste von localdive im hellen Modus"></td>
    <td width="50%"><img src="../assets/overlay/overlay-dark-acting@2x.png" alt="Aktionsleiste und Zeiger von localdive im dunklen Modus"></td>
  </tr>
  <tr>
    <td align="center"><sub>Zuhören im hellen Modus</sub></td>
    <td align="center"><sub>Aktion im dunklen Modus</sub></td>
  </tr>
</table>
<p align="center"><sub>Mit der integrierten FakeSession gerendert. Die dauerhafte Leiste wird bei einer Anfrage größer und zwischen Anfragen zu einem kleinen Bereitschaftspunkt.</sub></p>

## Funktionen

- **Die Entscheidungsschleife** wählt jede Aktion mit einem Vorwärtsdurchlauf und einer Wahrscheinlichkeit. Das optionale Sprachmodell verfasst Antworten, einzugebenden Text und gesprochene Statusmeldungen.
- **Der Ausführen-Modus** erledigt eine Aufgabe. Er kann klicken, tippen, scrollen, ziehen, Anwendungen öffnen und Tasten drücken.
- **Der Zeig-es-mir-Modus** zeigt auf das richtige Bedienelement, zeichnet einen Ring oder Rahmen und erklärt den nächsten Schritt. In diesem Modus klickt localdive nicht.
- **Sprache** hört weiter zu, zeigt Transkript und Antwort auf dem Bildschirm und spricht auf Wunsch.
- **MCP** stellt anderen Agenten lokale Werkzeuge für Bildschirm, Eingabe und Sprache bereit.
- **Das Hermes-Agent-Plugin** bietet dieselben Werkzeuge als natives Plugin an.

Die dauerhaft laufende Oberfläche, Spracheingabe und globalen Tastenkürzel zeigen Sie mit:

```sh
localdive up
```

Fordern Sie eine Anleitung ohne Automatisierung an:

```sh
localdive do "Show me where to change the wallpaper" --show
localdive point "the Save button"
```

Leiten Sie eine Anfrage an `act`, `show`, `answer` oder `ask` weiter:

```sh
localdive run "Show me where to change the wallpaper"
```

Weitere Einzelheiten finden Sie unter [Ausführen und Zeig es mir](../modes.md), [Sprache](../voice.md) und [Sicherheit](../safety.md).

## So funktioniert es

localdive besteht aus vier lokalen Komponenten. Jede ist austauschbar, und beliebige Teilmengen lassen sich verwenden:

1. **Sprache, optional:** VoxCPM bietet Sprachsynthese und Stimmklonen. Der leichtere sherpa-onnx-Pfad verwendet Kokoro oder Piper zum Sprechen und Moonshine zum Zuhören. Sie können stattdessen tippen.
2. **Deixis, Klicker und Zeiger:** sieht den Bildschirm und zeigt auf das Ziel oder klickt darauf.
3. **Entscheidungsmodell:** wählt jede Aktion. Verwenden Sie Deem-4B für Englisch, Karar-4B für Türkisch, Wähler-4B für Deutsch, ein unverändertes Qwen-Modell oder ein anderes Modell mit Logprobs.
4. **Sprachmodell, optional:** schreibt gesprochene oder angezeigte Antworten, einzugebenden Text und Antworten des Assistenten.

Mit allen vier Komponenten erhalten Sie einen Sprachassistenten, der den Computer bedient. Alternativ führen Sie nur den Klicker, also Deixis und ein Entscheidungsmodell, über CLI, einen MCP-Client oder Hermes aus.

Für jede Aktion erfasst localdive den Bildschirm und liest den Barrierefreiheitsbaum des Betriebssystems. Das Entscheidungsmodell bewertet eine kurze Liste beschrifteter Aktionen in einem Vorwärtsdurchlauf. localdive liest die Wahrscheinlichkeiten aus dem ersten Antworttoken. Ab `act_min_confidence` führt localdive die Aktion nach Prüfung durch die Sicherheitsrichtlinie aus. Unterhalb des Grenzwerts fragt es nach. Elementrahmen aus dem Barrierefreiheitsbaum liefern Ziele, Deixis dient als visuelle Rückfallebene. Nach jeder Aktion prüft localdive vor der nächsten Entscheidung auf eine Bildschirmänderung.

Die ältere Werkzeugschleife des Sprachmodells bleibt mit `--planner llm` verfügbar. Siehe [Modelle](../models.md), [Architektur](../architecture.md) und [Konfiguration](../configuration.md).

## localdive und Skydive

Dieser Vergleich beruht auf den am 14. Dezember 2026 veröffentlichten Angaben zum Start. localdive ist ein unabhängiges Projekt und nicht mit OpenAI verbunden.

| | localdive | OpenAI Skydive |
|---|---|---|
| Plattformen | Windows, macOS, Linux | Zum Start die ChatGPT-Desktop-App für macOS |
| Preis | Kostenlos, Apache-2.0 | Pro-Tarife für $100 oder $500 pro Monat; Business-Premium-Nutzer sind ebenfalls berechtigt |
| Regionen | Keine regionale Sperre | Der Pro-Start schließt EWR, Vereinigtes Königreich und Schweiz aus |
| Modelle | Ein lokales Entscheidungsmodell wählt Aktionen; Sprach- und Grounding-Modelle verarbeiten Wörter und Ziele | OpenAI GPT-6-Familie in der Cloud |
| Bildschirm und Audio | Bleiben mit lokalen Endpunkten auf Ihrem Rechner | Bildschirmbilder und Audio werden an OpenAI gestreamt |
| Open Source | Apache-2.0 | In den zitierten Startinformationen ist keine Quellcodeveröffentlichung aufgeführt |
| MCP | Lokaler MCP-Server und Hermes-Agent-Plugin | In den zitierten Startinformationen ist keine MCP-Schnittstelle aufgeführt |

Die Produkte setzen unterschiedliche Schwerpunkte. Weitere lokale und gehostete Alternativen finden Sie im [belegten Vergleich](../comparison.md).

## Modelle

Profile in `src/localdive/models.toml` wählen ein Sprachmodell und ein Grounding-Modell. Das Sprachmodell dient zugleich als Standard-Entscheidungsmodell, daher erfordert die Entscheidungsschleife keinen zusätzlichen Download. Diese Tags entsprechen den im Code ausgelieferten Werten.

| Profil | Hardwareempfehlung | Sprachmodell und Standard-Entscheidungsmodell | Augen |
|---|---|---|---|
| `tiny` | CPU, 8 GB RAM | `qwen3.5:2b` | `mertkayacs/deixis-0.8b:q4_k_m` |
| `balanced` | 16 GB RAM | `qwen3.5:4b` | `mertkayacs/deixis-4b:q4_k_m` |
| `max` | 24-GB-GPU oder Apple Silicon mit 32 GB RAM | `qwen3.5:27b` | `mertkayacs/deixis-4b:q4_k_m` |
| `hermes` | 16 GB RAM | `hermes3:8b` | `mertkayacs/deixis-4b:q4_k_m` |

```sh
localdive models list
localdive models pull balanced
```

Sie können Sprach- und Augenmodell auch mit jedem OpenAI-kompatiblen Server verbinden. Ein eigener Endpunkt für das Entscheidungsmodell muss Logprobs des ersten Tokens zurückgeben. [Modelle](../models.md) und [Konfiguration](../configuration.md) beschreiben Endpunkte, Entscheidungsmodelle und Adapter.

## Nutzung durch Ihren Agenten

Starten Sie MCP mit diesem Befehl aus dem Quellrepository:

```sh
uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

Eine vorhandene Installation kann direkt `localdive mcp` ausführen.

### Hermes Agent

Fügen Sie diesen Eintrag in `~/.hermes/config.yaml` ein:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

Das native Plugin ist aus einem Klon dieses Repositorys verfügbar:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
```

Siehe [Hermes-Leitfaden](../hermes.md).

### Claude Desktop

Fügen Sie den Eintrag in `claude_desktop_config.json` ein und starten Sie Claude Desktop neu:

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

Fügen Sie den Eintrag für ein Projekt in `.cursor/mcp.json` oder für alle Projekte in `~/.cursor/mcp.json` ein:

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

Fügen Sie den Eintrag in `~/.codex/config.toml` ein:

```toml
[mcp_servers.localdive]
command = "uvx"
args = ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

### OpenCode

Fügen Sie den Eintrag in `opencode.jsonc` ein:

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

Weitere Clients und Anbietervoreinstellungen finden Sie unter [docs/integrations](../integrations/README.md) oder im [MCP-Leitfaden](../mcp.md).

## Sicherheit

- Text auf dem Bildschirm gilt als nicht vertrauenswürdige Eingabe und darf keine neue Aufgabe autorisieren.
- Riskante Aktionen verlangen eine Bestätigung, sofern Sie nicht ausdrücklich `--yolo` oder `--allow-risky` verwenden.
- `--dry-run` zeigt geplante Aktionen an, ohne Maus- oder Tastatureingaben zu senden.
- Zweimal Escape, die Stopptaste oder Ctrl+C beendet die aktuelle Aufgabe.
- Aktionen werden auf Ihrem Rechner als JSONL protokolliert.

## Datenschutz

Keine Telemetrie, kein Konto. Mit lokalen Endpunkten bleiben Bildschirmaufnahmen, Audio und Modellprompts auf Ihrem Computer. Mikrofonaudio wird auf Ihrem Rechner vom lokalen Sprachmodell verarbeitet. Installation und erste Modelldownloads benötigen Netzwerkzugriff. Ein entfernter Modellendpunkt verändert diese Grenze, wie in der [Konfiguration](../configuration.md) beschrieben. MCP-Clients erhalten Werkzeugergebnisse, deshalb besitzt ein gehosteter Agent einen eigenen Datenpfad für Bildschirmaufnahmen und Transkripte.

## Dokumentation

- [Installation](../install.md)
- [Modelle](../models.md)
- [Sprache](../voice.md)
- [Duplex-Sitzungen](../duplex.md)
- [Ausführen und Zeig es mir](../modes.md)
- [Konfiguration](../configuration.md)
- [MCP](../mcp.md) und [Hermes Agent](../hermes.md)
- [Sicherheit](../safety.md)
- [Fehlerbehebung](../troubleshooting.md)
- [Vergleich](../comparison.md)
- [Architektur](../architecture.md)
- [FAQ](../faq.md)
- [README-Übersetzungen](README.md)

## Roadmap

Geplante Arbeiten und aktuelle Plattformeinschränkungen stehen in [ROADMAP.md](../../ROADMAP.md).

## Mitwirken

Lesen Sie [CONTRIBUTING.md](../../CONTRIBUTING.md), suchen Sie nach [Good First Issues](https://github.com/EschatiaLabs/localdive/labels/good%20first%20issue) oder nehmen Sie an den [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions) teil. Fragen zur Einrichtung, Hardwareergebnisse und Dokumentationskorrekturen sind willkommen.

## Häufige Fragen

### Gibt es eine kostenlose Alternative zu Skydive?

localdive ist kostenlos und unter Apache-2.0 lizenziert. Es verwendet Modelle auf Ihrer Hardware und benötigt weder Abonnement noch Konto. Kosten für Hardware und Strom sowie eigenständige Modellbedingungen gelten weiterhin.

### Funktioniert es unter Windows?

Ja. Normale Windows-Anwendungen werden unterstützt. Zur Steuerung einer Anwendung mit erhöhten Rechten muss localdive ebenfalls in einem erhöhten Fenster laufen. Der [Installationsleitfaden](../install.md) erklärt diese Berechtigungsgrenze.

### Hört es ständig zu?

localdive wird einmal gestartet und bleibt im Hintergrund bereit. Solange Sprache eingeschaltet und das Mikrofon nicht stummgeschaltet ist, bleibt es offen, damit Sie ohne Tastenkürzel sprechen können. Schalten Sie es im Infobereich oder mit dem Stummschaltkürzel stumm, wechseln Sie zu Push-to-Talk oder deaktivieren Sie das Zuhören. Bei lokalen Endpunkten verarbeitet das lokale Sprachmodell die Audiodaten auf Ihrem Rechner.

### Welche Modelle werden benötigt?

Die Standardprofile verwenden Qwen oder Hermes als Sprach- und Standard-Entscheidungsmodell sowie Deixis über Ollama als Augenmodell. Das Entscheidungsmodell nutzt das Sprachmodell erneut, daher entsteht kein zusätzlicher Download. Sprache verwendet sherpa-onnx-Modelle. Sie können ein anderes Modell über einen OpenAI-kompatiblen Endpunkt konfigurieren.

### Verlassen Daten meinen Computer?

Mit lokalen Endpunkten bleiben Bildschirmbilder, Audio und Prompts auf Ihrem Computer. localdive besitzt keine Telemetrie und benötigt kein Konto. Installationsprogramme und erste Modelldownloads greifen auf das Netzwerk zu. Von localdive geöffnete Anwendungen behalten ihr eigenes Netzwerkverhalten. MCP-Clients empfangen Werkzeugergebnisse, und ein gehosteter Client kann sie an seinen Anbieter weiterleiten.

### Können Claude oder Hermes localdive verwenden?

Ja. Claude Desktop, Claude Code und Hermes Agent können sich über MCP verbinden. Hermes Agent besitzt zusätzlich ein Plugin mit 12 Werkzeugen. Siehe [MCP](../mcp.md) und [Hermes](../hermes.md).

### Worin unterscheidet es sich von Clicky?

Das Open-Source-Repository Clicky beschreibt einen macOS-Begleiter und Tutor, dessen dokumentierte Pipeline externe Dienste nutzt. localdive führt seine Modellpipeline lokal aus, unterstützt Windows, macOS und Linux, bietet die Modi Ausführen und Zeig es mir sowie MCP- und Hermes-Werkzeuge. Dieser Vergleich bezieht sich auf das Clicky-Repository und nicht auf den separaten Dienst HeyClicky.

### Funktioniert Linux unter Wayland?

X11 wird vollständig unterstützt. Verwenden Sie unter Wayland eine X11-Sitzung oder XWayland und prüfen Sie die Umgebung mit `localdive doctor`. Native Portal- und ydotool-Backends stehen auf der [Roadmap](../../ROADMAP.md).

## Sternverlauf

[![Sternverlauf](https://api.star-history.com/svg?repos=EschatiaLabs/localdive&type=Date)](https://star-history.com/#EschatiaLabs/localdive&Date)

Wenn localdive für Sie nützlich ist, markieren Sie das Repository mit einem Stern. So finden Sie es später wieder und machen es für andere sichtbar.

## Grundlage

localdive verwendet [mss](https://github.com/BoboTiG/python-mss), [pynput](https://github.com/moses-palmer/pynput), [Pillow](https://python-pillow.org/), [httpx](https://www.python-httpx.org/), [Typer](https://typer.tiangolo.com/), [platformdirs](https://platformdirs.readthedocs.io/), das [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [NumPy](https://numpy.org/), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), [sounddevice](https://python-sounddevice.readthedocs.io/), [PySide6](https://www.qt.io/qt-for-python), [pyobjc](https://pyobjc.readthedocs.io/), [UI Automation für Windows](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows), [Ollama](https://ollama.com/) und [uv](https://docs.astral.sh/uv/).

## Lizenz

Apache-2.0. Modellgewichte und Sprachressourcen besitzen eigene Lizenzen, die zusammen mit ihren Quellen in der Modellregistrierung aufgeführt sind.

Erstellt von [Eschatia Labs](https://eschatialabs.com).

---

<sub>Gefällt Ihnen dieses Projekt? [Werden Sie Sponsor](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive) und zeigen Sie hier Ihr Unternehmen oder Produkt.</sub>
