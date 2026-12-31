"""Mit echten Containern: Die Datenbank fällt aus und kommt zurück."""

import pytest

from docx_baukasten import docx, p
from umgebung import Browser

pytestmark = pytest.mark.docker


def test_datenbank_faellt_aus_und_kommt_zurueck(container):
    ich = Browser(container)
    ich.zaehle(docx(p("vorher")), "vorher.docx")
    assert ich.anfrage("GET", "/health") == (200, {"status": "ok", "datenbank": "ok"})
    assert container.zustand() == "healthy"

    container.compose("stop", "db")
    status, antwort = ich.anfrage("GET", "/health")
    assert (status, antwort["datenbank"]) == (503, "nicht erreichbar")
    status, antwort = ich.zaehle(docx(p("eins zwei")), "waehrend.docx")
    assert (status, antwort["gespeichert"]) == (200, False)
    container.warte_auf("unhealthy")

    container.compose("start", "db")
    container.warte_auf("healthy")
    assert [e["dateiname"] for e in ich.verlauf()] == ["vorher.docx"]
    assert container.details("app")["RestartCount"] == 0  # erholt sich ohne Neustart
