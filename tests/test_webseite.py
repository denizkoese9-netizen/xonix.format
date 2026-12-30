"""Webseite und Schnittstelle, ohne Browser."""

import io
import pathlib
import re

import pytest

from app import create_app, docx_lesen
from docx_baukasten import docx, h1, p, r

APP = pathlib.Path(__file__).parent.parent / "app"


@pytest.fixture
def klient():
    return create_app().test_client()


def sende(klient, daten, name="probe.docx"):
    return klient.post("/api/zaehlen", data={"datei": (io.BytesIO(daten), name)})


def test_startseite(klient):
    antwort = klient.get("/")
    assert antwort.status_code == 200
    assert "Word-Datei hierher ziehen" in antwort.text


def test_version_im_fuss(monkeypatch):
    monkeypatch.setenv("APP_VERSION", "abc1234")
    assert "Version abc1234" in create_app().test_client().get("/").text


def test_zaehlen(klient):
    antwort = sende(klient, docx(h1("Titel"), p("eins zwei")), "Bericht über Äpfel.docx")
    assert antwort.status_code == 200
    assert antwort.json["dateiname"] == "Bericht über Äpfel.docx"
    assert [a["titel"] for a in antwort.json["abschnitte"]] == ["Titel"]
    assert antwort.json["abschnitte"][0]["zahlen"]["text"]["woerter"] == 3


def test_antwort_enthaelt_keinen_dokumenttext(klient):
    assert "Geheimwort" not in sende(klient, docx(h1("Titel"), p("Geheimwort"))).text


def test_html_im_titel_bleibt_text(klient):
    """Der Server schickt JSON, das Skript setzt nur textContent."""
    boese = "<img src=x onerror=alert(1)>"
    antwort = sende(klient, docx(h1(r(boese))), "<b>x</b>.docx")
    assert antwort.mimetype == "application/json"
    assert antwort.json["abschnitte"][0]["titel"] == boese
    skript = (APP / "static" / "seite.js").read_text(encoding="utf-8")
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", skript)


def test_fehlermeldung(klient):
    antwort = sende(klient, b"%PDF", "a.pdf")
    assert (antwort.status_code, antwort.json["fehler"]) == (400, docx_lesen.NUR_DOCX)


def test_ohne_datei(klient):
    assert klient.post("/api/zaehlen").status_code == 400


def test_zu_grosse_anfrage(klient):
    antwort = sende(klient, bytes(docx_lesen.MAX_DATEI + 200_000))
    assert (antwort.status_code, antwort.json["fehler"]) == (413, docx_lesen.ZU_GROSS)


def test_nichts_von_fremden_servern(klient):
    assert "default-src 'none'" in klient.get("/").headers["Content-Security-Policy"]
    for datei in ("templates/index.html", "static/stil.css", "static/seite.js"):
        assert not re.search(r"(https?:)?//[a-z]", (APP / datei).read_text(encoding="utf-8")), datei
