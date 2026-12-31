"""Mit echten Containern: Verlauf und Schutz der Daten."""

import hashlib

import pytest

from docx_baukasten import docx, h1, p
from umgebung import Browser, docker

pytestmark = pytest.mark.docker


def test_verlauf_zeigen_und_loeschen(container):
    ich, andere = Browser(container), Browser(container)
    for name in ("eins.docx", "Bericht über Äpfel.docx", "drei.docx"):
        status, antwort = ich.zaehle(docx(h1("Titel"), p("eins zwei")), name)
        assert (status, antwort["gespeichert"]) == (200, True)
    andere.zaehle(docx(p("x")), "fremd.docx")

    eintraege = ich.verlauf()
    assert [e["dateiname"] for e in eintraege] == ["drei.docx", "Bericht über Äpfel.docx", "eins.docx"]
    assert {k: eintraege[0][k] for k in ("woerter", "zeichen", "zeichen_ohne", "absaetze")} == {
        "woerter": 3, "zeichen": 14, "zeichen_ohne": 13, "absaetze": 2}
    assert [e["dateiname"] for e in andere.verlauf()] == ["fremd.docx"]
    assert Browser(container).verlauf() == []

    # Fremde Einträge lassen sich nicht löschen, auch wenn man die Nummer kennt.
    andere.anfrage("DELETE", f"/api/verlauf/{eintraege[0]['id']}")
    assert len(ich.verlauf()) == 3
    ich.anfrage("DELETE", f"/api/verlauf/{eintraege[1]['id']}")
    assert [e["dateiname"] for e in ich.verlauf()] == ["drei.docx", "eins.docx"]
    ich.anfrage("DELETE", "/api/verlauf")
    assert ich.verlauf() == []
    assert len(andere.verlauf()) == 1


@pytest.mark.parametrize("name", ["'; DROP TABLE zaehlungen; --.docx", "<img src=x onerror=alert(1)>.docx", "ä" * 400 + ".docx", "a\x00b.docx"])
def test_boesartige_dateinamen(container, name):
    ich = Browser(container)
    status, antwort = ich.zaehle(docx(p("x")), name)
    assert (status, antwort["gespeichert"]) == (200, True)
    assert ich.verlauf()[0]["dateiname"] == name.replace("\x00", "")[:255]


def test_inhalt_und_kennung_stehen_nirgends(container):
    ich = Browser(container)
    ich.zaehle(docx(h1("Geheimtitel"), p("Geheimwort")), "geheimname.docx")
    kennung = ich.cookie.split("=", 1)[1]
    auszug = container.compose("exec", "-T", "db", "pg_dump", "-U", "wortzaehler", "wortzaehler").stdout
    logs = container.compose("logs").stdout
    assert "geheimname.docx" in auszug and "geheimname.docx" not in logs
    assert hashlib.sha256(kennung.encode()).hexdigest() in auszug
    for wort in ("Geheimtitel", "Geheimwort", kennung):
        assert wort not in auszug and wort not in logs


def test_passwort_steht_nicht_in_logs_oder_einstellungen(container):
    passwort = container.passwort()
    assert len(passwort) == 64
    assert passwort not in container.compose("logs").stdout
    for dienst in ("init", "db", "app"):
        assert passwort not in str(container.details(dienst))
    assert passwort not in docker("history", "--no-trunc", container.details("app")["Config"]["Image"]).stdout
