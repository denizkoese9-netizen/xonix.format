# Wortzähler für Word-Dateien

Webseite, auf die man eine Word-Datei (`.docx`) zieht und sofort die Anzahl Wörter, Zeichen und Absätze sieht, gesamthaft und je Kapitel.

Das Projekt entsteht als Anwendungs- und Transferleistung im Modul Applications Engineering (HF Wirtschaftsinformatik). Im Zentrum stehen Betrieb und Deployment. Den Code schreibt eine KI, Ziele, Freigaben und Prüfung liegen beim Menschen. Der Auftrag an die KI steht in [CLAUDE.md](CLAUDE.md).

## Stand

**Im Aufbau.** App und Datenbank laufen in Containern, mit Verlauf und Healthcheck. Veröffentlichung und automatisches Deployment folgen. Die Anleitung zum Starten mit einem einzigen Befehl kommt mit der Abgabeversion.

## Mit Containern starten

Braucht Docker mit Compose. Solange das Image noch nicht in ghcr.io liegt, wird es zuerst gebaut, im Projektordner:

```powershell
docker build -t ghcr.io/denizkoese9-netizen/xonix.format:main .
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
| Image (geplant) | GitHub Actions baut es und legt es in ghcr.io ab |
| Veröffentlichung (geplant) | Cloudflare Quick Tunnel |
| Aktualisierung (geplant) | Ein Container auf dem Laptop holt neue Images selbst ab |

## Struktur

| Pfad | Inhalt |
|---|---|
| `app/docx_lesen.py` | Öffnet und prüft die hochgeladene Datei |
| `app/zaehlung.py` | Zählregeln |
| `app/verlauf.py` | Verlauf in der Datenbank |
| `app/templates/`, `app/static/` | Oberfläche. Schrift Archivo unter der Lizenz OFL 1.1 |
| `Dockerfile`, `.dockerignore` | Bauanleitung für das App-Image |
| `betrieb/compose.yaml` | Container, Netze und Volumes |
| `tests/` | Automatische Tests |
| `tests/testdateien/` | Künstliche Word-Dateien, erzeugt mit `tests/testdateien_erzeugen.py` |
| `requirements.txt` | Bibliotheken mit festen Versionen |
| `CLAUDE.md` | Auftrag und Regeln für die KI |

## Umgang mit Daten

- Hochgeladene Dateien werden nur im Arbeitsspeicher verarbeitet und nie gespeichert.
- In der Datenbank stehen nur Dateiname, Zeitpunkt und Zahlen, nie der Text oder die Kapiteltitel des Dokuments.
- Jeder Browser sieht nur seinen eigenen Verlauf. Dafür erhält er bei der ersten Zählung ein Cookie mit einer zufälligen Kennung. In der Datenbank steht davon nur die Prüfsumme.
- Passwörter und Tokens gehören nicht in dieses Repository.
