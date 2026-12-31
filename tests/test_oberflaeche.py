"""Prüft die Texte der Seite in einem echten Browser (Edge oder Chrome, unsichtbar).

Der Browser öffnet die Seite einmal, zeigt nacheinander mehrere Ergebnisse an
und gibt die sichtbaren Texte zurück. Ohne Browser werden die Tests übersprungen.
"""

import html
import json
import os
import pathlib
import re
import shutil
import subprocess

import pytest

from app import create_app
from app.docx_lesen import lies
from app.zaehlung import zaehle
from docx_baukasten import docx, h1, lead, p

STATISCH = pathlib.Path(__file__).parent.parent / "app" / "static"

FAELLE = {
    "ein Zeichen": docx(p("a")),
    "leer": docx(p()),
    "ohne Kapitel": docx(p("eins zwei"), p("drei")),
    "mit Kapitel": docx(p("Titelblatt"), h1("Start"), p("eins")),
    "nur Lead": docx(p("Titelblatt"), lead("Quellen")),
}

EINTRAG = {"id": 7, "zeitpunkt": "2026-12-31T13:05:00+00:00",
           "woerter": 1234, "zeichen": 1, "zeichen_ohne": 1, "absaetze": 1}
VERLAUF = [EINTRAG | {"dateiname": "<b>x</b>.docx"}, EINTRAG | {"dateiname": "b.docx", "woerter": 1}]

SKRIPT = """
const text = (wurzel, wahl) => wurzel.querySelector(wahl).textContent;
const ergebnis = {};
for (const [name, daten] of Object.entries(FAELLE)) {
  zeigeErgebnis(daten);
  ergebnis[name] = {
    gross: [...document.querySelectorAll(".zahlen div")].map((d) => `${text(d, "dd")} ${text(d, "dt")}`),
    ansage: text(document, "#ansage"),
    zeilen: [...document.querySelectorAll("#kapitel li")].map((z) => ({
      titel: text(z, ".kapitel-titel"),
      woerter: text(z, ".kapitel-woerter"),
      rest: text(z, ".kapitel-rest"),
    })),
  };
}
const verlauf = () => ({
  zeilen: [...document.querySelectorAll("#verlauf-liste li")].map((z) => ({
    name: text(z, ".verlauf-name"),
    woerter: text(z, ".verlauf-woerter"),
    rest: text(z, ".verlauf-rest"),
    zeit: text(z, ".verlauf-zeit"),
    knopf: z.querySelector("button").getAttribute("aria-label"),
  })),
  leer: !document.querySelector("#verlauf-leer").hidden,
  leeren: !document.querySelector("#verlauf-leeren").hidden,
});
zeigeVerlauf(VERLAUF);
ergebnis.verlauf = verlauf();
zeigeVerlauf([]);
ergebnis["verlauf leer"] = verlauf();
const ausgabe = document.createElement("pre");
ausgabe.id = "pruefung";
ausgabe.textContent = JSON.stringify(ergebnis);
document.body.append(ausgabe);
"""


def finde_browser():
    for name in ("google-chrome", "chromium", "chrome", "msedge"):
        if pfad := shutil.which(name):
            return pfad
    for pfad in (
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ):
        if pathlib.Path(pfad).exists():
            return pfad
    return None


@pytest.fixture(scope="module")
def seite(tmp_path_factory):
    browser = finde_browser()
    if browser is None:
        # In der Pipeline (GitHub setzt CI) wäre ein stilles Überspringen ein falsches «bestanden».
        assert not os.environ.get("CI"), "In der Pipeline muss ein Browser vorhanden sein"
        pytest.skip("Weder Edge noch Chrome gefunden")
    ordner = tmp_path_factory.mktemp("seite")
    daten = {
        name: {"dateiname": "probe.docx", "abschnitte": zaehle(lies(inhalt, "probe.docx"))}
        for name, inhalt in FAELLE.items()
    }
    (ordner / "pruefung.js").write_text(f"const FAELLE = {json.dumps(daten)}, VERLAUF = {json.dumps(VERLAUF)};\n{SKRIPT}", encoding="utf-8")
    quelle = create_app(verlauf=object()).test_client().get("/").text.replace('"/static/', f'"{STATISCH.as_uri()}/')
    quelle = quelle.replace("</head>", '<script src="pruefung.js" defer></script></head>')
    (ordner / "seite.html").write_text(quelle, encoding="utf-8")

    lauf = subprocess.run(
        [browser, "--headless=new", "--disable-gpu", "--no-first-run",
         f"--user-data-dir={ordner / 'profil'}", "--dump-dom", (ordner / "seite.html").as_uri()],
        capture_output=True, encoding="utf-8", errors="replace", timeout=60,
    )
    fund = re.search(r'<pre id="pruefung">(.*?)</pre>', lauf.stdout, re.S)
    assert fund, f"Die Seite lief nicht durch (Code {lauf.returncode})"
    return json.loads(html.unescape(fund[1]))


def test_einzahl_bei_den_grossen_zahlen(seite):
    assert seite["ein Zeichen"]["gross"] == [
        "1 Wort", "1 Zeichen mit Leerzeichen", "1 Zeichen ohne Leerzeichen", "1 Absatz",
    ]
    assert seite["ein Zeichen"]["ansage"] == "1 Wort, 1 Absatz"


def test_einzahl_in_der_kapitelliste(seite):
    zeile = seite["ein Zeichen"]["zeilen"][0]
    assert zeile["woerter"] == "1 Wort"
    assert zeile["rest"] == "1 Zeichen mit Leerzeichen, 1 ohne, 1 Absatz"


@pytest.mark.parametrize("fall, woerter, absaetze", [
    ("leer", "0 Wörter", "0 Absätze"),
    ("ohne Kapitel", "3 Wörter", "2 Absätze"),
])
def test_mehrzahl(seite, fall, woerter, absaetze):
    """Auch nach einem Dokument mit nur einem Wort steht wieder die Mehrzahl."""
    assert (seite[fall]["gross"][0], seite[fall]["gross"][3]) == (woerter, absaetze)
    assert seite[fall]["ansage"] == f"{woerter}, {absaetze}"


@pytest.mark.parametrize("fall, titel", [
    ("ohne Kapitel", ["Gesamter Text"]),
    ("mit Kapitel", ["Vor dem ersten Kapitel", "Start"]),
    ("nur Lead", ["Vor dem ersten Kapitel", "Quellen"]),
])
def test_name_des_ersten_eintrags(seite, fall, titel):
    assert [z["titel"] for z in seite[fall]["zeilen"]] == titel


def test_verlauf_zeigt_eintraege_als_text(seite):
    erster, zweiter = seite["verlauf"]["zeilen"]
    assert erster["name"] == "<b>x</b>.docx"
    assert erster["knopf"] == "<b>x</b>.docx aus dem Verlauf löschen"
    assert (erster["woerter"], zweiter["woerter"]) == ("1’234 Wörter", "1 Wort")
    assert erster["rest"] == "1 Zeichen mit Leerzeichen, 1 ohne, 1 Absatz"
    assert re.fullmatch(r"\d\d\.\d\d\.2026, \d\d:05", erster["zeit"])
    assert (seite["verlauf"]["leer"], seite["verlauf"]["leeren"]) == (False, True)


def test_leerer_verlauf(seite):
    assert seite["verlauf leer"] == {"zeilen": [], "leer": True, "leeren": False}
