"""Bösartige und falsche Dateien: Die App lehnt sie mit einer verständlichen Meldung ab."""

import io
import logging
import tempfile
import zipfile

import pytest

from app import create_app, docx_lesen
from app.docx_lesen import DateiFehler, lies
from app.zaehlung import zaehle
from docx_baukasten import W, docx, docx_teile, p, paket


def abgelehnt(daten, name="probe.docx"):
    with pytest.raises(DateiFehler) as fehler:
        zaehle(lies(daten, name))
    return str(fehler.value)


def mit_dokument(xml):
    return paket(docx_teile(p("x")) | {"word/document.xml": xml})


def test_altes_doc_format():
    alt = docx_lesen.OLE_KENNUNG + bytes(500) + docx_lesen.WORD_ALT_KENNUNG
    assert abgelehnt(alt, "alt.doc") == docx_lesen.ALTES_FORMAT
    assert abgelehnt(alt, "umbenannt.docx") == docx_lesen.ALTES_FORMAT


def test_kennwort():
    geschuetzt = docx_lesen.OLE_KENNUNG + bytes(500) + docx_lesen.KENNWORT_KENNUNG
    assert abgelehnt(geschuetzt) == docx_lesen.KENNWORT


@pytest.mark.parametrize("daten, name", [
    (b"%PDF-1.7", "a.pdf"),
    (b"nur Text", "a.txt"),
    (docx(p("x")), "ohne-endung"),
])
def test_andere_dateien(daten, name):
    assert abgelehnt(daten, name) == docx_lesen.NUR_DOCX


@pytest.mark.parametrize("daten", [
    b"%PDF-1.7",
    b"nur Text",
    docx_lesen.OLE_KENNUNG + bytes(500),  # altes Office-Format, aber nicht Word
    paket({"xl/workbook.xml": "<x/>"}),  # ZIP ohne Word-Inhalt
    paket(docx_teile(p("x")) | {"word/document.xml": "<buch/>"}),
], ids=["PDF", "Text", "altes Office", "anderes ZIP", "anderes XML"])
def test_endung_docx_aber_kein_word(daten):
    assert abgelehnt(daten, "umbenannt.docx") == (
        "Die Datei endet auf .docx, ist aber kein gültiges Word-Dokument. "
        "Öffne sie in Word und speichere sie neu als .docx."
    )


def test_leere_datei():
    assert abgelehnt(b"") == docx_lesen.LEER


def test_abgeschnittene_datei():
    ganz = docx(p("x"))
    assert abgelehnt(ganz[: len(ganz) // 2]) == docx_lesen.BESCHAEDIGT


def test_kaputtes_xml():
    assert abgelehnt(mit_dokument("<w:document")) == docx_lesen.BESCHAEDIGT


def test_datei_ueber_10_mb():
    assert abgelehnt(b"PK" + bytes(docx_lesen.MAX_DATEI)) == docx_lesen.ZU_GROSS


def test_zip_bombe():
    bombe = mit_dokument(" " * (docx_lesen.MAX_ENTPACKT + 1))
    assert len(bombe) < 100_000  # verpackt winzig
    assert abgelehnt(bombe) == docx_lesen.ZU_UMFANGREICH


def test_zip_bombe_mit_gelogener_groesse():
    bombe = mit_dokument(" " * (docx_lesen.MAX_ENTPACKT + 1))
    echt = (docx_lesen.MAX_ENTPACKT + 1).to_bytes(4, "little")
    assert echt in bombe
    meldung = abgelehnt(bombe.replace(echt, (100).to_bytes(4, "little")))
    assert meldung in (docx_lesen.BESCHAEDIGT, docx_lesen.ZU_UMFANGREICH)


def test_zu_viele_xml_elemente():
    viele = f'<w:document xmlns:w="{W}">' + "<w:p/>" * (docx_lesen.MAX_KLAMMERN + 1) + "</w:document>"
    assert abgelehnt(mit_dokument(viele)) == docx_lesen.ZU_UMFANGREICH


def test_zu_viele_eintraege():
    viele = {f"x{n}": "" for n in range(docx_lesen.MAX_EINTRAEGE + 1)}
    assert abgelehnt(paket(viele)) == docx_lesen.ZU_UMFANGREICH


def test_sehr_tiefe_verschachtelung():
    tief = f'<w:document xmlns:w="{W}">' + "<w:p>" * 5000 + "</w:p>" * 5000 + "</w:document>"
    assert abgelehnt(mit_dokument(tief)) == docx_lesen.BESCHAEDIGT


def test_externe_entitaet_liest_keine_fremde_datei(tmp_path):
    geheim = tmp_path / "geheim.txt"
    geheim.write_text("streng geheim")
    xml = (
        f'<!DOCTYPE w:document [<!ENTITY g SYSTEM "{geheim.as_uri()}">]>'
        f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>&g;</w:t></w:r></w:p></w:body></w:document>'
    )
    assert abgelehnt(mit_dokument(xml)) == docx_lesen.UNERLAUBT


def test_billion_laughs():
    stufen = "".join(f'<!ENTITY a{n} "{f"&a{n - 1};" * 10}">' for n in range(1, 10))
    xml = (
        f'<!DOCTYPE w:document [<!ENTITY a0 "haha">{stufen}]>'
        f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>&a9;</w:t></w:r></w:p></w:body></w:document>'
    )
    assert abgelehnt(mit_dokument(xml)) in (docx_lesen.UNERLAUBT, docx_lesen.BESCHAEDIGT)


def test_nichts_landet_auf_der_festplatte(monkeypatch):
    """Flask würde Dateien ab 500 KB sonst als temporäre Datei ablegen."""
    def verboten(*args, **kwargs):
        raise AssertionError("temporäre Datei angelegt")

    for name in ("TemporaryFile", "SpooledTemporaryFile", "NamedTemporaryFile", "mkstemp"):
        monkeypatch.setattr(tempfile, name, verboten)
    monkeypatch.setattr("werkzeug.formparser.SpooledTemporaryFile", verboten)

    puffer = io.BytesIO(docx(p("eins zwei")))
    with zipfile.ZipFile(puffer, "a", zipfile.ZIP_STORED) as archiv:
        archiv.writestr("word/media/bild.png", bytes(3_000_000))
    puffer.seek(0)
    antwort = create_app().test_client().post("/api/zaehlen", data={"datei": (puffer, "gross.docx")})
    assert antwort.status_code == 200


def test_text_steht_nicht_im_log(caplog):
    caplog.set_level(logging.DEBUG)
    klient = create_app().test_client()
    for daten in (docx(p("Geheimwort")), mit_dokument("<Geheimwort><kaputt></Geheimwort>")):
        klient.post("/api/zaehlen", data={"datei": (io.BytesIO(daten), "a.docx")})
    assert "Geheimwort" not in caplog.text
