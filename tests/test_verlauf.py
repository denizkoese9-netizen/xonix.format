"""Verlauf und /health ohne Docker, mit einer Datenbank-Attrappe."""

import io

import pytest

from app import create_app
from app.verlauf import VerlaufFehler
from docx_baukasten import docx, h1, p, tabelle


class Attrappe:
    def __init__(self, gestoert=False):
        self.gestoert = gestoert
        self.aufrufe = []

    def _merke(self, *aufruf):
        if self.gestoert:
            raise VerlaufFehler
        self.aufrufe.append(aufruf)

    def pruefe(self):
        self._merke("pruefe")

    def speichere(self, kennung, dateiname, zahlen):
        self._merke("speichere", kennung, dateiname, zahlen)

    def liste(self, kennung):
        self._merke("liste", kennung)
        return []

    def loesche(self, kennung, nr=None):
        self._merke("loesche", kennung, nr)


def zaehle(klient, daten, name="probe.docx"):
    return klient.post("/api/zaehlen", data={"datei": (io.BytesIO(daten), name)})


@pytest.fixture
def verlauf():
    return Attrappe()


@pytest.fixture
def klient(verlauf):
    # Die Seite setzt ein Secure-Cookie, der Testbrowser schickt es nur über https zurück.
    klient = create_app(verlauf).test_client()
    klient.environ_base["wsgi.url_scheme"] = "https"
    return klient


def test_gespeichert_werden_nur_name_und_gesamtzahlen(klient, verlauf):
    antwort = zaehle(klient, docx(h1("Geheimtitel"), p("Geheimwort zwei"), tabelle(["drei"])), "a.docx")
    assert antwort.json["gespeichert"] is True
    (_, _, name, zahlen), = verlauf.aufrufe
    assert name == "a.docx"
    assert zahlen == {"woerter": 4, "zeichen": 30, "zeichen_ohne": 29, "absaetze": 3}


def test_abgelehnte_datei_kommt_nicht_in_den_verlauf(klient, verlauf):
    assert zaehle(klient, b"%PDF").status_code == 400
    assert verlauf.aufrufe == []


def test_cookie(klient, verlauf):
    cookie = zaehle(klient, docx(p("x"))).headers["Set-Cookie"]
    assert all(f"; {teil}" in cookie for teil in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/", "Max-Age="))
    zaehle(klient, docx(p("x")))
    erste, zweite = (aufruf[1] for aufruf in verlauf.aufrufe)
    assert erste == zweite and len(erste) >= 43  # 32 zufällige Bytes


def test_jeder_browser_bekommt_eine_eigene_kennung(verlauf):
    for _ in range(2):
        zaehle(create_app(verlauf).test_client(), docx(p("x")))
    assert verlauf.aufrufe[0][1] != verlauf.aufrufe[1][1]


def test_ohne_zaehlung_kein_cookie_und_leerer_verlauf(klient, verlauf):
    assert "Set-Cookie" not in klient.get("/").headers
    assert klient.get("/api/verlauf").json == {"eintraege": []}
    assert klient.delete("/api/verlauf").status_code == 204
    assert verlauf.aufrufe == []


def test_loeschen(klient, verlauf):
    klient.set_cookie("kennung", "abc", domain="localhost")
    klient.delete("/api/verlauf/12")
    klient.delete("/api/verlauf")
    assert verlauf.aufrufe == [("loesche", "abc", 12), ("loesche", "abc", None)]


def test_health(klient):
    assert klient.get("/health").status_code == 200


def test_ohne_datenbank_gibt_es_trotzdem_zahlen():
    klient = create_app(Attrappe(gestoert=True)).test_client()
    klient.set_cookie("kennung", "abc", domain="localhost")
    antwort = zaehle(klient, docx(p("eins zwei")))
    assert antwort.status_code == 200
    assert antwort.json["gespeichert"] is False
    assert "Set-Cookie" not in antwort.headers
    assert klient.get("/health").status_code == 503
    assert klient.get("/api/verlauf").status_code == 503
    assert klient.delete("/api/verlauf").status_code == 503


def test_text_auf_der_seite(klient, monkeypatch):
    """Die Seite sagt, was gespeichert wird. Ohne Datenbank wird nichts gespeichert."""
    monkeypatch.delenv("DB_HOST", raising=False)
    mit, ohne = klient.get("/").text, create_app().test_client().get("/").text
    assert "Gespeichert werden nur Dateiname, Zeitpunkt und Zahlen, der Inhalt nie." in mit
    assert "nicht gespeichert" not in mit
    assert "Die Datei wird nur gezählt, nicht gespeichert." in ohne
    assert 'id="verlauf"' not in ohne


def test_vergessene_datenbank_faellt_auf(monkeypatch):
    monkeypatch.delenv("DB_HOST", raising=False)
    assert create_app().test_client().get("/health").status_code == 503
