"""Mit echten Containern: Verlauf und Passwort überstehen Neustarts."""

import pytest

from docx_baukasten import docx, p
from umgebung import Browser

pytestmark = pytest.mark.docker


def test_daten_und_passwort_ueberstehen_zwei_neustarts(container):
    ich = Browser(container)
    ich.zaehle(docx(p("eins zwei drei")), "bleibt.docx")
    vorher, passwort, nummer = ich.verlauf(), container.passwort(), container.details("db")["Id"]
    assert len(passwort) == 64
    for _ in range(2):
        container.compose("down")
        container.starte()
        assert ich.verlauf() == vorher
        assert container.passwort() == passwort
    assert container.details("db")["Id"] != nummer  # es waren wirklich neue Container
    assert "Passwort vorhanden" in container.compose("logs", "init").stdout
