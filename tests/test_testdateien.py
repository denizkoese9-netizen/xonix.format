"""Zählt die Word-Dateien in tests/testdateien/ und vergleicht mit den Werten von Hand."""

import io
import zipfile

import pytest

from app.docx_lesen import lies
from app.zaehlung import HERKUENFTE, MASSE, summe, zaehle
from erwartete_zahlen import ALLE, KAPITEL, NUR_HAUPTTEIL, OHNE
from testdateien_erzeugen import DATEIEN, ORDNER


def abschnitte(name):
    return zaehle(lies((ORDNER / name).read_bytes(), name))


def werte(zahlen):
    return tuple(zahlen[m] for m in MASSE)


@pytest.mark.parametrize("name", ALLE)
def test_alle(name):
    assert werte(summe(abschnitte(name))) == ALLE[name]


@pytest.mark.parametrize("name, aus", OHNE)
def test_ohne(name, aus):
    an = [h for h in HERKUENFTE if h != aus]
    assert werte(summe(abschnitte(name), an)) == OHNE[name, aus]


@pytest.mark.parametrize("name", NUR_HAUPTTEIL)
def test_nur_hauptteil(name):
    an = [h for h in HERKUENFTE if h != "tabelle"]
    assert werte(summe(abschnitte(name), an, ["kapitel"])) == NUR_HAUPTTEIL[name]


@pytest.mark.parametrize("name", KAPITEL)
def test_je_kapitel(name):
    ergebnis = [(a["art"], a["titel"], werte(summe([a]))) for a in abschnitte(name)]
    assert ergebnis == KAPITEL[name]


def test_dateien_sind_aktuell():
    """Die abgelegten Dateien stimmen mit dem Erzeuger überein."""
    def inhalt(daten):
        archiv = zipfile.ZipFile(io.BytesIO(daten))
        return {n: archiv.read(n) for n in archiv.namelist()}

    assert {d.name for d in ORDNER.glob("*.docx")} == set(DATEIEN) == set(ALLE)
    for name, daten in DATEIEN.items():
        assert inhalt((ORDNER / name).read_bytes()) == inhalt(daten), name
