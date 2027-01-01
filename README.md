# Wortzähler für Word-Dateien

Webseite, auf die man eine Word-Datei (`.docx`) zieht und sofort die Anzahl Wörter, Zeichen und Absätze sieht, gesamthaft und je Kapitel.

Das Projekt entsteht als Anwendungs- und Transferleistung im Modul Applications Engineering (HF Wirtschaftsinformatik). Im Zentrum stehen Betrieb und Deployment. Den Code schreibt eine KI, Ziele, Freigaben und Prüfung liegen beim Menschen. Der Auftrag an die KI steht in [CLAUDE.md](CLAUDE.md).

## Stand

**Im Aufbau.** App und Datenbank laufen in Containern, mit Verlauf und Healthcheck. Die Veröffentlichung über einen Tunnel lässt sich einschalten. GitHub Actions testet jeden Push auf `main` und legt danach das Image in ghcr.io ab. Ein Updater auf dem Laptop holt es dort ab und ersetzt die App. Die Anleitung zum Starten mit einem einzigen Befehl kommt mit der Abgabeversion.

## Mit Containern starten

Braucht Docker mit Compose. Das Image kommt aus ghcr.io, ohne Anmeldung:

```powershell
cd betrieb
docker compose up -d
```

Danach http://localhost:8765 öffnen, mit Chrome, Edge oder Firefox. Safari nimmt das Cookie für den Verlauf ohne HTTPS je nach Version nicht an.

| Zweck | Befehl im Ordner `betrieb/` |
|---|---|
| Zustand ansehen | `docker compose ps` |
| Stoppen, Daten bleiben | `docker compose down` |
| Anderer Port | Datei `betrieb/.env` mit der Zeile `APP_PORT=8090` |

**Achtung:** `docker compose down -v` löscht den Verlauf und das Datenbank-Passwort endgültig.

Das Passwort entsteht beim ersten Start zufällig und liegt nur in einem Docker-Volume. `/health` prüft App und Datenbank. Docker wertet den Endpunkt alle 10 Sekunden aus.

Die App erhält höchstens 768 MB Arbeitsspeicher und 100 Prozesse. Gemessen am 31.12.2026: Eine normale Datei mit 10 MB braucht rund 115 MB, acht gleichzeitig rund 245 MB. Erreicht eine bösartige Datei die Grenze, brechen laufende Zählungen ab, danach arbeitet die App weiter.

## Öffentlich erreichbar machen

**Achtung:** Danach kann jede Person mit der Adresse die Seite benutzen. Ohne die Datei `.env` starten weder Tunnel noch Updater.

Im Ordner `betrieb/`:

```powershell
Copy-Item .env.example .env
docker compose up -d
docker compose logs tunnel | Select-String "https://[a-z0-9-]+\.trycloudflare\.com"
```

Die letzte Zeile der Ausgabe zeigt die Adresse. Sie wechselt bei jedem Start des Tunnels, und Cloudflare garantiert keine Verfügbarkeit.

Wer den Updater nicht will, setzt in `.env` vor dem Start `COMPOSE_PROFILES=tunnel`.

## Automatische Aktualisierung

Der Container `updater` fragt jede Minute bei ghcr.io nach dem Image, das in `.env` bei `APP_TAG` steht. Ist es neu, ersetzt er die App. Datenbank und Tunnel fasst er nicht an.

| Zweck | Vorgehen im Ordner `betrieb/` |
|---|---|
| Log ansehen | `docker compose logs updater` |
| Zurück auf eine frühere Version | In `.env` die Commit-Kennung eintragen, zum Beispiel `APP_TAG=1a2b3c4`. Der Updater wechselt beim nächsten Durchlauf. |
| Wieder die neueste Version | In `.env` wieder `APP_TAG=main` eintragen |

- **Sicherheit:** Der Updater hat über den Docker-Socket vollen Zugriff auf Docker und damit auf den Rechner. Er hat kein Netz und keinen Port und sieht nur den Ordner `betrieb/`, diesen nur lesend. Wer auf `main` pushen darf, bringt Code auf diesen Rechner.
- **Ohne Internet** läuft die App weiter. Der Fehler steht bei jedem Durchlauf im Log.
- **Grenze:** Er ersetzt nur das Image. Änderungen an `compose.yaml` oder am Port brauchen `docker compose up -d`. Dieser Befehl kann die App einmal neu erstellen, auch wenn sie gleich geblieben ist.

## Tunnel und Updater einzeln ein- und ausschalten

Im Ordner `betrieb/`. Die Zeile `COMPOSE_PROFILES` in `.env` bestimmt, was startet: `tunnel`, `updater` oder `tunnel,updater`.

| Zweck | Vorgehen |
|---|---|
| Ausschalten | Zuerst `docker compose rm -sf tunnel` oder `docker compose rm -sf updater`, dann den Namen aus der Zeile entfernen |
| Einschalten | Den Namen in die Zeile eintragen, dann `docker compose up -d` |

Die Reihenfolge beim Ausschalten ist wichtig: Nur die Zeile zu ändern beendet einen laufenden Container nicht, auch nicht mit `docker compose down`.

## Lokal starten (Entwicklung)

Mit Python 3.14 unter Windows, im Projektordner:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m flask --app app run
```

Danach http://127.0.0.1:5000 öffnen. So läuft die App ohne Datenbank und darum ohne Verlauf.

| Tests | Befehl |
|---|---|
| Schnelle Tests. Die Oberfläche braucht Edge oder Chrome, sonst wird sie übersprungen. | `.\.venv\Scripts\python -m pytest` |
| Tests mit echten Containern. Sie laufen unter eigenem Namen `xonix-test-…` und löschen nur ihre eigenen Volumes. | `.\.venv\Scripts\python -m pytest -m docker` |

## Pipeline

[`.github/workflows/pipeline.yml`](.github/workflows/pipeline.yml) läuft auf GitHub:

| Auslöser | Was passiert |
|---|---|
| Push auf `main` | Alle Tests, auch die mit Containern. Nur wenn sie bestehen, wird das Image für Intel/AMD und ARM gebaut und abgelegt. |
| Pull Request | Nur die Tests, nie ein Image |

Jedes Image erhält zwei Tags: `main` zeigt immer auf das neueste, die Commit-Kennung mit 7 Zeichen bleibt bestehen. Dieselbe Kennung steht im Fuss der Seite. Die Pipeline braucht kein eigenes Token, nur das eingebaute von GitHub.

## Zählregeln

Ein Wort ist alles, was zwischen Leerräumen steht. Nicht mitgezählt werden Kopf- und Fusszeilen, automatische Kapitelnummern, als gelöscht markierter Text und versteckter Text (in Word «Ausgeblendet»).

### Unterschiede zu Word

Vergleiche in Word mit «Überprüfen», «Wörter zählen» und dem Häkchen bei «Textfelder, Fuss- und Endnoten berücksichtigen». Diese Unterschiede sind gewollt, gemessen am 30.12.2026 mit Word 16.0 (Build 20729):

| Fall | Word | Diese App |
|---|---|---|
| Automatische Kapitelnummer | zählt als Wort | zählt nicht |
| Ziffer einer Fuss- oder Endnote | zählt als Zeichen, im Text und in der Notiz | zählt nicht |
| Punkt direkt nach dieser Ziffer | zählt als eigenes Wort | gehört zum Wort davor |
| Alleinstehender Gedankenstrich ( – ) | zählt nicht als Wort | zählt als Wort |
| Schmales Leerzeichen (U+2009, U+202F) | trennt Wörter nicht | trennt Wörter |

## Technik

| Bereich | Lösung |
|---|---|
| App | Python mit Flask |
| Datenbank | PostgreSQL in einem eigenen Container, ohne Port am Rechner |
| Start | `docker compose` |
| Image | GitHub Actions baut es und legt es in ghcr.io ab |
| Veröffentlichung | Cloudflare Quick Tunnel in einem eigenen Container, ohne Zugang zur Datenbank |
| Aktualisierung | Ein Container auf dem Laptop holt neue Images selbst ab: offizielles Docker-CLI-Image mit eigener Schleife |

## Struktur

| Pfad | Inhalt |
|---|---|
| `app/docx_lesen.py` | Öffnet und prüft die hochgeladene Datei |
| `app/zaehlung.py` | Zählregeln |
| `app/verlauf.py` | Verlauf in der Datenbank |
| `app/templates/`, `app/static/` | Oberfläche. Schrift Archivo unter der Lizenz OFL 1.1 |
| `Dockerfile`, `.dockerignore` | Bauanleitung für das App-Image |
| `.github/workflows/pipeline.yml` | Tests, Image bauen und ablegen |
| `betrieb/compose.yaml` | Container, Netze und Volumes |
| `betrieb/.env.example` | Vorlage für die Einstellungen auf dem öffentlichen Rechner |
| `tests/` | Automatische Tests |
| `tests/testdateien/` | Künstliche Word-Dateien, erzeugt mit `tests/testdateien_erzeugen.py` |
| `requirements.txt` | Bibliotheken mit festen Versionen |
| `CLAUDE.md` | Auftrag und Regeln für die KI |

## Umgang mit Daten

- Hochgeladene Dateien werden nur im Arbeitsspeicher verarbeitet und nie gespeichert.
- In der Datenbank stehen nur Dateiname, Zeitpunkt und Zahlen, nie der Text oder die Kapiteltitel des Dokuments.
- Jeder Browser sieht nur seinen eigenen Verlauf. Dafür erhält er bei der ersten Zählung ein Cookie mit einer zufälligen Kennung. In der Datenbank steht davon nur die Prüfsumme.
- Passwörter und Tokens gehören nicht in dieses Repository.
