# localdive installieren

Übersetzung der [englischen Installationsanleitung](../../install.md).

localdive unterstützt Windows, macOS und Linux. Sie benötigen Python 3.11 oder neuer. Für die Standardprofile muss außerdem [Ollama](https://ollama.com) auf demselben Rechner laufen.

## Installation

### Mit npm auf allen Betriebssystemen

Der einfachste Einstieg auf allen Betriebssystemen ist die Installation mit npm. Sie benötigen Node.js 18 oder neuer. Außerdem muss sich entweder uv oder pipx über `PATH` aufrufen lassen.

```sh
npx localdive
npm install -g localdive
```

### macOS und Linux

```sh
brew install eschatialabs/tap/localdive
```

### Windows

```powershell
scoop bucket add eschatialabs https://github.com/EschatiaLabs/scoop-bucket
scoop install localdive
```

### Mit uv auf allen Betriebssystemen

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

### Mit pipx auf allen Betriebssystemen

```sh
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

Der npm-Launcher startet localdive aus dem Wheel der festgelegten GitHub-Version mit dem Extra `all`.

Das Extra `all` umfasst das PySide6-Overlay, die Sprachunterstützung mit sherpa-onnx, sounddevice und die plattformspezifischen Frameworks. Das Basispaket enthält die Kommandozeilenschnittstelle, den MCP-Server, die Clients für lokale Laufzeitumgebungen, die Bildschirmaufnahme, die Aktionen und die Steuerungsschleife des Agenten.

## Deinstallation

Wenn Sie localdive mit uv installiert haben, entfernen Sie es mit dem folgenden Befehl.

```sh
uv tool uninstall localdive
```

Bei der Deinstallation können lokale Dateien zurückbleiben. Mit `localdive config path` ermitteln Sie **vor der Deinstallation** den genauen Speicherort der Konfiguration auf Ihrem System.

Falls Sie auch die lokalen Dateien entfernen möchten, suchen Sie im Konfigurationsverzeichnis Ihres Benutzerkontos nach `config.toml` und im Datenverzeichnis nach `actions.jsonl` (dem standardmäßigen Aktionsprotokoll). Heruntergeladene Sprachmodelle liegen im Cache von platformdirs unter `localdive/models`. Unter [Lokale Dateien](../../architecture.md#local-files) erfahren Sie, was die einzelnen Verzeichnisse enthalten. Löschen Sie nur Dateien, die Sie nicht mehr benötigen.

## Modelle einrichten

Starten Sie Ollama. Mit dem folgenden Befehl prüft localdive Ihren Rechner und schlägt ein Profil vor.

```sh
localdive setup
```

Der Befehl ändert nichts. Er zeigt an, welches Profil zum verfügbaren Arbeitsspeicher passt und welche Modelle noch fehlen. Der nächste Befehl lädt die fehlenden Modelle herunter, speichert das Profil und prüft alle Komponenten von localdive.

```sh
localdive setup --yes
```

Wenn Sie den Befehl nach einem abgebrochenen Download erneut ausführen, wird der Download an der letzten Stelle fortgesetzt. Ihre Tastenkürzel und anderen Einstellungen bleiben erhalten. Da Sie Anfragen auch eintippen können, laden Sie die Modelle für die Sprachsteuerung separat herunter.

```sh
localdive models pull voice
```

Sie können auch selbst ein anderes Profil auswählen.

```sh
localdive models list
localdive models pull balanced
```

Der erste Befehl startet localdive. Das Programm läuft anschließend im Hintergrund und hört weiter zu. Sie können das Mikrofon jederzeit stummschalten. Mit dem zweiten Befehl aktivieren Sie den automatischen Start bei der Anmeldung, damit localdive nach einem Neustart wieder bereit ist.

```sh
localdive up
localdive autostart enable
```

## Berechtigungen unter macOS

macOS vergibt die Berechtigungen an die App, die localdive startet. Wenn Sie den Befehl selbst eingeben, ist das Terminal oder iTerm. Startet ein Agent oder MCP-Client den Server, braucht dieser die Berechtigungen. `localdive doctor` zeigt den Namen der App an. Jede App braucht eigene Berechtigungen. Eine erfolgreiche Prüfung im Terminal gilt daher nur für das Terminal.

1. Unter **Systemeinstellungen > Datenschutz & Sicherheit > Aufnahme von Bildschirm & Systemaudio** erlauben Sie localdive, den Bildschirminhalt zu sehen. Unter macOS 13 und älter heißt die Einstellung **Bildschirmaufnahme**.
2. Unter **Systemeinstellungen > Datenschutz & Sicherheit > Bedienungshilfen** erlauben Sie localdive, den Mauszeiger und die Tastatur zu steuern und systemweite Tastenkürzel zu verwenden.
3. Unter **Systemeinstellungen > Datenschutz & Sicherheit > Mikrofon** erlauben Sie localdive, gesprochene Anfragen aufzunehmen. Wenn Sie nur Text eingeben, können Sie diese Berechtigung auslassen.

Beenden Sie die betreffende App nach einer Änderung und öffnen Sie sie erneut. Führen Sie dann `localdive doctor` aus. Prüfen Sie das Mikrofon mit `localdive doctor --voice`.

## Windows-Berechtigungen und Apps mit erhöhten Rechten

Im Alltag genügt ein normales PowerShell-Fenster. Windows verhindert, dass ein Prozess mit Standardrechten Eingaben an eine App mit erhöhten Rechten sendet. Wenn die Zielanwendung als Administrator ausgeführt wird, starten Sie localdive ebenfalls in einem PowerShell-Fenster mit Administratorrechten.

Bei Standardrechten zeigt `localdive doctor` den Hinweis `Windows input` an. Starten Sie localdive nur dann mit erhöhten Rechten, wenn die Zielanwendung dies erfordert.

## Grafische Sitzungen unter Linux

X11 wird vollständig unterstützt. Stellen Sie sicher, dass `DISPLAY` gesetzt ist, und starten Sie localdive innerhalb der grafischen Sitzung.

Unter Wayland sind Eingabe und Bildschirmaufnahme in dieser Version eingeschränkt. Verwenden Sie eine X11-Sitzung oder XWayland. In einer Wayland-Sitzung zeigt `localdive doctor` den Hinweis `Display` an. Native Backends für Portale und ydotool sind in der [ROADMAP.md](../../../ROADMAP.md) vorgesehen.

Auf einem Rechner ohne grafische Sitzung meldet die Diagnose `No display detected`. Installieren und konfigurieren Sie eine grafische Desktopumgebung, bevor Sie die Werkzeuge für Bildschirmaufnahme oder Eingabe verwenden.

## Nächste Schritte

- Probieren Sie `localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"` aus.
- Unter [Modelle](../../models.md) finden Sie passende Modell-Tags für Ihre Hardware.
- Lesen Sie die [Sicherheitshinweise](../../safety.md), bevor Sie autonome Aktionen erlauben.
- Wenn die Diagnose `FIX` meldet, lesen Sie die [Anleitung zur Fehlerbehebung](../../troubleshooting.md).
