"""Mit echten Containern: Grenzen für Speicher und Prozesse der App."""

import http.client
import io
import os
import urllib.error
import zipfile

import pytest

from app.docx_lesen import MAX_DATEI, MAX_ENTPACKT
from docx_baukasten import W, docx, docx_teile, h1, p, paket
from umgebung import Browser

pytestmark = pytest.mark.docker


def auf_10_mb(daten):
    """Füllt mit einem Bild auf, das sich nicht komprimieren lässt."""
    puffer = io.BytesIO(daten)
    with zipfile.ZipFile(puffer, "a", zipfile.ZIP_STORED) as archiv:
        archiv.writestr("word/media/bild.png", os.urandom(MAX_DATEI - len(daten) - 1000))
    return puffer.getvalue()


def test_grenzen_sind_gesetzt(container):
    einstellungen = container.details("app")["HostConfig"]
    assert einstellungen["Memory"] == einstellungen["MemorySwap"] == 768 * 1024 * 1024
    assert einstellungen["PidsLimit"] == 100


def test_datei_mit_10_mb_funktioniert(container):
    daten = auf_10_mb(docx(h1("Titel"), *[p("wort " * 20)] * 5000))
    assert MAX_DATEI - 2000 < len(daten) <= MAX_DATEI
    status, antwort = Browser(container).zaehle(daten)
    assert (status, antwort["gespeichert"]) == (200, True)
    assert sum(a["zahlen"]["text"]["woerter"] for a in antwort["abschnitte"]) == 100_001


def test_boesartige_datei_stoert_die_app_nur_kurz(container):
    """Millionen von XML-Attributen brauchen mehr Speicher, als die App bekommt."""
    absatz = "<w:p " + " ".join(f'a{n}="b"' for n in range(1000)) + "/>"
    viele = absatz * ((MAX_ENTPACKT - 100_000) // len(absatz))
    xml = f'<w:document xmlns:w="{W}"><w:body>{viele}</w:body></w:document>'
    try:
        Browser(container).zaehle(paket(docx_teile(p("x")) | {"word/document.xml": xml}))
    except (urllib.error.URLError, http.client.HTTPException, OSError):
        pass  # Die Verbindung bricht ab, wenn die Grenze greift.
    container.warte_auf("healthy", sekunden=30)
    assert Browser(container).zaehle(docx(p("eins zwei")))[0] == 200
    assert container.details("app")["RestartCount"] == 0
