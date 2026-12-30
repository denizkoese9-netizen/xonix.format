# Projektauftrag: Wortzähler für Word-Dateien

## Rollen

- Ich bin verantwortlich für Betrieb und Deployment. Ich gebe Ziele vor, gebe Schritte frei und prüfe das Ergebnis. Ich schreibe selbst keinen Code und keine Konfiguration.
- Du entwickelst und richtest ein. Du arbeitest lokal auf meinem Laptop.
- Ich bin Anfänger bei Docker Compose, Git und GitHub Actions. Erkläre jeden Schritt kurz, auf Deutsch und mit einem Beispiel aus der IT-Praxis.

## Arbeitsweise

1. Arbeite in den Etappen unten. Nach jeder Etappe hältst du an und wartest auf meine Freigabe.
2. Vor jeder Änderung sagst du: was du machst, warum, welche Alternative es gibt und welches Risiko besteht.
3. Behaupte nie, dass etwas funktioniert, ohne es ausgeführt zu haben. Zeige mir den Befehl und die Ausgabe.
4. Wenn du unsicher bist, sag es. Erfinde keine Optionen, Versionen oder Testergebnisse.
5. Installiere oder lösche nichts auf dem Laptop ohne meine ausdrückliche Freigabe.
6. Führe `notizen/protokoll.md` nach (Ordner `notizen/` steht in `.gitignore`). Du trägst Datum, meinen Auftrag und deinen Vorschlag ein. Entscheid und Begründung lässt du leer, die schreibe ich selbst.

## Was die App kann

Eine Webseite, auf die ich eine Word-Datei ziehe und sofort Zahlen sehe.

**Anzeige**
- Wörter
- Zeichen mit Leerzeichen
- Zeichen ohne Leerzeichen
- Absätze
- dieselben Zahlen je Kapitel (Kapitel = Formatvorlage «Überschrift 1»)

**Zum An- und Abwählen** (Zahlen ändern sich sofort, ohne die Datei neu hochzuladen)
- Tabellen
- Fuss- und Endnoten
- Textfelder
- einzelne Kapitel
- Schnellwahl «Alle» und «Nur Hauptteil»

**Verlauf**
- Jede Zählung wird in der Datenbank gespeichert: Dateiname, Zeitpunkt, Zahlen.
- Der Verlauf lässt sich anzeigen und löschen.
- Die Seite ist öffentlich erreichbar. Deshalb sieht jeder Browser nur seinen eigenen Verlauf (zufällige Kennung in einem Cookie mit `HttpOnly`, `Secure` und `SameSite`).

**Zählregeln**
- Ein Wort ist alles, was zwischen Leerräumen steht.
- Nicht mitgezählt werden Kopf- und Fusszeilen, automatische Kapitelnummern und als gelöscht markierter Text.
- Text, den Word intern auf mehrere Teile aufteilt, zählt als ein Wort.
- Unterstützt wird `.docx`. Bei `.doc`, Dateien mit Kennwort und anderen Dateien erscheint eine verständliche Meldung.

## Gestaltung

- Deutsch mit Schweizer Schreibweise (ss statt ß), Zahlen als 1’234.
- Klar und grosszügig: ein grosses farbiges Ablagefeld, darunter sehr grosse Ziffern, dann die Schalter, dann die Kapitel als Liste mit Balken.
- Eine Akzentfarbe, sonst Schwarz und Weiss. Heller und dunkler Modus.
- Gut bedienbar auf dem Handy und mit der Tastatur.
- Schriften und Skripte liegen im Projekt, nichts wird von fremden Servern geladen.
- Im Fuss steht klein die laufende Version (Commit-Kennung). Damit weise ich nach, dass ein neues Deployment live ist.

## Technische Vorgaben

- Python mit Flask, PostgreSQL.
- App und Datenbank laufen in getrennten Containern und starten mit `docker compose`.
- Der Code liegt in meinem GitHub-Repository.
- GitHub Actions baut das Image und legt es in der GitHub Container Registry (ghcr.io) ab.
- Die App wird über einen Cloudflare Quick Tunnel (trycloudflare.com) veröffentlicht. Der Tunnel läuft als eigener Container und braucht kein Konto.
- Ausser der KI darf nichts etwas kosten.
- Versionen fest angeben, kein `latest` für Fremd-Images.

## Muss-Punkte

1. **Daten bleiben erhalten:** Nach einem Neustart der Container ist der Verlauf noch da.
2. **Keine Secrets im Repository,** auch nicht in der Git-History. Prüfe das vor jedem Commit.
3. **Healthcheck:** Die App hat einen Endpunkt `/health`, der auch die Datenbankverbindung prüft. Docker wertet ihn aus.
4. **Automatisches Deployment:** Ein Push auf `main` bringt die neue Version ohne Handarbeit live. GitHub erreicht den Laptop nicht von aussen. Lege mir mindestens drei kostenlose Varianten vor, je mit Sicherheitsrisiken, und berücksichtige, dass das Repository öffentlich ist. Prüfe bei jedem Werkzeug, ob es noch gepflegt wird. Ich entscheide.

## Abgabeversion

- Eine Drittperson muss die abgegebene Version mit einem einzigen Befehl starten können, ohne etwas anzupassen und ohne Zugangsdaten von mir.
- Das Datenbank-Passwort darf trotzdem nicht im Repository stehen. Schlage eine Lösung vor, zum Beispiel ein zufälliges Passwort, das beim ersten Start erzeugt wird.
- Die Abgabeversion bekommt ein festes Tag, zum Beispiel `v1.0.0`.

## Sicherheit

- Hochgeladene Dateien nur im Arbeitsspeicher verarbeiten, nie speichern. Der Text des Dokuments kommt weder in die Datenbank noch in die Logs.
- Maximale Dateigrösse 10 MB. Schutz gegen ZIP-Bomben und gegen bösartiges XML (externe Entitäten).
- Dateinamen und Kapiteltitel immer als Text ausgeben, nie als HTML.
- Der App-Container läuft nicht als root.
- Die Datenbank ist von aussen nicht erreichbar, auch nicht über einen Port am Laptop.
- `.gitignore` enthält mindestens: `.env`, `notizen/`, `*.pdf`, `*.docx` (ausser künstlichen Testdateien in `tests/`).

## Etappen

| Etappe | Inhalt | Ich prüfe |
|---|---|---|
| 0 | Lesen, Rückfragen, Architektur mit Mermaid-Diagramm, Varianten für das Deployment. **Noch kein Code.** | Plan |
| 1 | Repository-Grundlage: `.gitignore`, `README.md`, Struktur | erster Commit |
| 2 | App mit Zählung und automatischen Tests | Zahlen gegen Word |
| 3 | Dockerfile, Compose, Datenbank, Volume, Healthcheck | Neustart, Verlauf noch da |
| 4 | Cloudflare Quick Tunnel | Aufruf am Handy ohne WLAN |
| 5 | GitHub Actions, Image in ghcr.io | Image sichtbar |
| 6 | Automatisches Deployment | Push, neue Version im Fuss |
| 7 | Abgabeversion mit Tag, Start in einem leeren Ordner | Start wie bei einer Drittperson |

Für die Tests in Etappe 2 erzeugst du künstliche Word-Dateien, deren Zahlen von Hand nachzählbar sind: aufgeteilte Wörter, Tabelle, Fussnote, Textfeld, gelöschter Text, leeres Dokument.
