"""ACHTUNG, LÖSUNGEN: Erst öffnen, wenn du selbst gezählt hast.














Von Hand gezählt, nicht mit der App berechnet.
Reihenfolge: Wörter, Zeichen mit Leerzeichen, Zeichen ohne Leerzeichen, Absätze.
"""

ALLE = {
    "hauptteil.docx": (22, 135, 124, 11),
    "aufgeteilte-woerter.docx": (4, 40, 38, 2),
    "tabelle.docx": (11, 57, 53, 7),
    "fussnote.docx": (12, 66, 58, 4),
    "textfeld.docx": (10, 57, 51, 4),
    "geloeschter-text.docx": (8, 49, 44, 3),
    "leer.docx": (0, 0, 0, 0),
    "inhaltssteuerelement.docx": (12, 88, 82, 6),
    "nicht-mitgezaehlt.docx": (4, 19, 17, 2),
}

# Dieselbe Datei, aber ein Schalter ist aus: (Datei, ausgeschaltete Herkunft)
OHNE = {
    ("tabelle.docx", "tabelle"): (6, 33, 29, 2),
    ("fussnote.docx", "notiz"): (7, 35, 30, 2),
    ("textfeld.docx", "textfeld"): (4, 24, 22, 2),
}

NUR_HAUPTTEIL = {
    "hauptteil.docx": (8, 54, 50, 4),
    "inhaltssteuerelement.docx": (8, 48, 44, 4),
}

# Je Abschnitt, alles eingeschaltet: (Art, Titel, Zahlen)
KAPITEL = {
    "hauptteil.docx": [
        ("vorspann", "", (2, 16, 15, 1)),
        ("kapitel", "Einleitung", (4, 28, 26, 2)),
        ("kapitel", "Ergebnis", (9, 54, 51, 6)),
        ("lead", "Anhang", (7, 37, 32, 2)),
    ],
    "inhaltssteuerelement.docx": [
        ("kapitel", "Einleitung", (4, 25, 23, 2)),
        ("lead", "Literaturverzeichnis", (4, 40, 38, 2)),
        ("kapitel", "Schluss", (4, 23, 21, 2)),
    ],
    "nicht-mitgezaehlt.docx": [
        ("kapitel", "Start", (4, 19, 17, 2)),
    ],
}
