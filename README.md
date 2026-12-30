# Wortzähler für Word-Dateien

Webseite, auf die man eine Word-Datei (`.docx`) zieht und sofort die Anzahl Wörter, Zeichen und Absätze sieht, gesamthaft und je Kapitel.

Das Projekt entsteht als Anwendungs- und Transferleistung im Modul Applications Engineering (HF Wirtschaftsinformatik). Im Zentrum stehen Betrieb und Deployment. Den Code schreibt eine KI, Ziele, Freigaben und Prüfung liegen beim Menschen. Der Auftrag an die KI steht in [CLAUDE.md](CLAUDE.md).

## Stand

**Im Aufbau.** Bisher gibt es nur die Grundlage des Repositorys, die App ist noch nicht lauffähig. Die Anleitung zum Starten folgt mit der Abgabeversion.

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
| `app/` | Quellcode der Webseite (noch leer) |
| `tests/` | Automatische Tests (noch leer) |
| `tests/testdateien/` | Künstliche Word-Dateien für die Tests (noch leer) |
| `CLAUDE.md` | Auftrag und Regeln für die KI |

## Umgang mit Daten

So ist die App geplant:

- Hochgeladene Dateien werden nur im Arbeitsspeicher verarbeitet und nie gespeichert.
- In der Datenbank stehen nur Dateiname, Zeitpunkt und Zahlen, nie der Text des Dokuments.
- Passwörter und Tokens gehören nicht in dieses Repository.
