"""Erzeugt die künstlichen Word-Dateien in tests/testdateien/.

Aufruf im Projektordner:  .venv\\Scripts\\python tests\\testdateien_erzeugen.py
"""

import pathlib

from docx_baukasten import (
    behaelter, docx, eingefuegt, endnote, fussnote, geloescht, h1, lead, p, r, tabelle, textfeld,
)

ORDNER = pathlib.Path(__file__).parent / "testdateien"

DATEIEN = {
    # Alles zusammen: Titelblatt, zwei Kapitel, Tabelle, Anhang als «Lead»
    "hauptteil.docx": docx(
        p("Meine Testarbeit"),
        h1("Einleitung"),
        p("Wir zählen Wörter."),
        h1("Ergebnis"),
        p("Die Tabelle folgt."),
        tabelle(["Monat", "Anzahl"], ["Januar", "zwölf Stück"]),
        lead("Anhang"),
        p("Dieser Text zählt nur bei Alle."),
    ),
    # Word teilt Wörter intern oft auf, zum Beispiel nach einer Korrektur
    "aufgeteilte-woerter.docx": docx(
        p(r("Donau"), r("dampf"), r("schiff")),
        p(r("Wort"), r("zähler "), r("zählt"), r(" rich"), r("tig")),
    ),
    "tabelle.docx": docx(
        p("Vor der Tabelle."),
        tabelle(["Fach", "Note"], ["Deutsch", "fünf"], ["Mathe", ""]),
        p("Nach der Tabelle."),
    ),
    "fussnote.docx": docx(
        p(r("Das steht im Text"), fussnote(2), r(".")),
        p(r("Ein zweiter Satz"), endnote(2), r(".")),
        fussnoten={2: "Quelle: Muster 2026"},
        endnoten={2: "Siehe Anhang"},
    ),
    "textfeld.docx": docx(
        p(r("Neben dem Textfeld."), textfeld(p("Ich stehe im Kasten."), p("Zweite Zeile."))),
        p("Ende."),
    ),
    # Änderungsmodus: Gelöschtes zählt nicht, Eingefügtes schon
    "geloeschter-text.docx": docx(
        p(r("Das ist "), geloescht("nicht ", 901), r("richtig.")),
        p(r("Hier wurde "), eingefuegt("etwas "), r("ergänzt.")),
        p(geloescht("Dieser Absatz ist weg.", 902), marke_geloescht=True),
        p("Schluss."),
    ),
    "leer.docx": docx(p()),
    # Festgelegt in der Planung (Etappe 0)
    "inhaltssteuerelement.docx": docx(
        h1("Einleitung"),
        p("Eins zwei drei."),
        behaelter(lead("Literaturverzeichnis"), p("Muster, Anna (2026).")),
        h1("Schluss"),
        p(r("Vier "), behaelter(r("fünf")), r(" sechs.")),
    ),
    # Kopfzeile, Fusszeile und die automatische Nummer «1» vor dem Kapitel
    "nicht-mitgezaehlt.docx": docx(
        h1("Start"),
        p("Nur das zählt."),
        kopfzeile="Kopfzeile zählt nicht",
        fusszeile="Fusszeile zählt nicht",
        nummeriert=True,
    ),
}

if __name__ == "__main__":
    ORDNER.mkdir(exist_ok=True)
    for name, inhalt in DATEIEN.items():
        (ORDNER / name).write_bytes(inhalt)
        print("geschrieben:", name)
