# Wortzähler für Word-Dateien

Webseite, auf die man eine Word-Datei (`.docx`) zieht und sofort die Anzahl Wörter, Zeichen und Absätze sieht, gesamthaft und je Kapitel.

Das Projekt entsteht als Anwendungs- und Transferleistung im Modul Applications Engineering (HF Wirtschaftsinformatik). Im Zentrum stehen Betrieb und Deployment. Den Code schreibt eine KI, Ziele, Freigaben und Prüfung liegen beim Menschen. Der Auftrag an die KI steht in [CLAUDE.md](CLAUDE.md).

## Stand

**Im Aufbau.** Zählung und Oberfläche laufen lokal mit Python. Verlauf, Datenbank, Container und Veröffentlichung folgen. Die Anleitung zum Starten mit einem Befehl kommt mit der Abgabeversion.

## Lokal starten (Entwicklung)

Mit Python 3.14 unter Windows, im Projektordner:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m flask --app app run
```

Danach http://127.0.0.1:5000 öffnen. Die Tests laufen mit `.\.venv\Scripts\python -m pytest`. Die Tests der Oberfläche brauchen Edge oder Chrome, sonst werden sie übersprungen.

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

## Geplante Technik

| Bereich | Lösung |
|---|---|
| App | Python mit Flask |
| Datenbank | PostgreSQL in einem eigenen Container |
| Start | `docker compose` |
| Image | GitHub Actions baut es und legt es in ghcr.io ab |
| Veröffentlichung | Cloudflare Quick Tunnel |
| Aktualisierung | Ein Container auf dem Laptop holt neue Images selbst ab |

## Struktur

| Pfad | Inhalt |
|---|---|
| `app/docx_lesen.py` | Öffnet und prüft die hochgeladene Datei |
| `app/zaehlung.py` | Zählregeln |
| `app/templates/`, `app/static/` | Oberfläche. Schrift Archivo unter der Lizenz OFL 1.1 |
| `tests/` | Automatische Tests |
| `tests/testdateien/` | Künstliche Word-Dateien, erzeugt mit `tests/testdateien_erzeugen.py` |
| `requirements.txt` | Bibliotheken mit festen Versionen |
| `CLAUDE.md` | Auftrag und Regeln für die KI |

## Umgang mit Daten

- Hochgeladene Dateien werden nur im Arbeitsspeicher verarbeitet und nie gespeichert.
- In der Datenbank (geplant) stehen nur Dateiname, Zeitpunkt und Zahlen, nie der Text des Dokuments.
- Passwörter und Tokens gehören nicht in dieses Repository.
