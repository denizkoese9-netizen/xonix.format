"""Einzelne Zählregeln, jede mit einer winzigen Datei im Arbeitsspeicher."""

import pytest

from app.docx_lesen import lies
from app.zaehlung import summe, zaehle
from docx_baukasten import (
    UEBERSCHRIFT, W, behaelter, docx, docx_teile, fussnote, geloescht, h1, lead, p, paket, r, tabelle, textfeld,
)


def zaehle_datei(*koerper, **optionen):
    return zaehle(lies(docx(*koerper, **optionen), "probe.docx"))


def woerter(*koerper, herkunft=None, **optionen):
    ergebnis = zaehle_datei(*koerper, **optionen)
    return summe(ergebnis, [herkunft])["woerter"] if herkunft else summe(ergebnis)["woerter"]


def run(xml):
    return f"<w:r>{xml}</w:r>"


@pytest.mark.parametrize("text, anzahl", [
    ("eins zwei", 2),
    ("eins   zwei", 2),
    ("eins\u00a0zwei", 2),  # geschütztes Leerzeichen
    ("eins/zwei", 1),
    ("eins-zwei", 1),
    ("eins \u2013 zwei", 3),  # der Gedankenstrich steht zwischen Leerräumen
    ("   ", 0),
])
def test_leerraum_trennt_woerter(text, anzahl):
    assert woerter(p(text)) == anzahl


@pytest.mark.parametrize("trenner, zeichen", [
    ("<w:tab/>", 9),
    ("<w:br/>", 9),
    ('<w:br w:type="page"/>', 8),  # wie Word: Seitenumbruch ist kein Zeichen
])
def test_tabulator_und_umbruch(trenner, zeichen):
    zahlen = summe(zaehle_datei(p(run(f"<w:t>eins</w:t>{trenner}<w:t>zwei</w:t>"))))
    assert (zahlen["woerter"], zahlen["zeichen"], zahlen["zeichen_ohne"]) == (2, zeichen, 8)


def test_geschuetzter_bindestrich_trennt_nicht():
    assert woerter(p(run("<w:t>E</w:t><w:noBreakHyphen/><w:t>Mail</w:t>"))) == 1


def test_leere_absaetze_zaehlen_nicht():
    assert summe(zaehle_datei(p(), p("eins"), p("  "), p("zwei")))["absaetze"] == 2


def test_link_zaehlt():
    assert woerter(p(r("eins "), f'<w:hyperlink w:anchor="x">{r("zwei drei")}</w:hyperlink>')) == 3


def test_formel_zaehlt():
    assert woerter(p(r("eins "), "<m:oMath><m:r><m:t>x+y</m:t></m:r></m:oMath>")) == 2


def test_feld_zaehlt_nur_das_ergebnis():
    feld = (
        run('<w:fldChar w:fldCharType="begin"/>') + run("<w:instrText> PAGEREF _Toc1 </w:instrText>")
        + run('<w:fldChar w:fldCharType="separate"/>') + r("Seite 7")
        + run('<w:fldChar w:fldCharType="end"/>')
    )
    assert woerter(p(r("siehe "), feld, r(" unten"))) == 4


def test_verschachtelte_behaelter():
    assert woerter(behaelter(behaelter(p(r("eins "), behaelter(behaelter(r("zwei"))))))) == 2


def test_behaelter_um_tabellenzeile():
    inhalt = tabelle(["eins"], ["zwei"]).replace("<w:tr>", "<w:sdt><w:sdtContent><w:tr>", 1)
    inhalt = inhalt.replace("</w:tr>", "</w:tr></w:sdtContent></w:sdt>", 1)
    assert woerter(inhalt, herkunft="tabelle") == 2


def test_verschobener_text_zaehlt_einmal():
    weg = f'<w:moveFrom w:id="1" w:author="T">{r("eins zwei")}</w:moveFrom>'
    neu = f'<w:moveTo w:id="2" w:author="T">{r("eins zwei")}</w:moveTo>'
    assert woerter(p(weg), p(neu)) == 2


def test_geloeschtes_absatzende_verbindet():
    zahlen = summe(zaehle_datei(p("Haus", marke_geloescht=True), p("tür")))
    assert (zahlen["woerter"], zahlen["absaetze"]) == (1, 1)


def test_geloeschte_fussnote_zaehlt_nicht():
    weg = f'<w:del w:id="1" w:author="T">{fussnote(2)}</w:del>'
    assert woerter(p(r("eins"), weg), fussnoten={2: "zwei drei"}) == 1


def test_fussnote_zaehlt_nur_einmal():
    assert woerter(p(fussnote(2), fussnote(2)), herkunft="notiz", fussnoten={2: "eins zwei"}) == 2


def test_fussnote_gehoert_zum_kapitel():
    erstes, zweites = zaehle_datei(h1("A"), p("x"), h1("B"), p(r("y"), fussnote(2)), fussnoten={2: "eins zwei"})
    assert erstes["zahlen"]["notiz"]["woerter"] == 0
    assert zweites["zahlen"]["notiz"]["woerter"] == 2


def test_textfeld_nur_als_alte_variante():
    alt = run(f'<w:pict><v:shape><v:textbox><w:txbxContent>{p("eins zwei")}</w:txbxContent></v:textbox></v:shape></w:pict>')
    assert woerter(p(alt), herkunft="textfeld") == 2


def test_textfeld_in_tabelle_zaehlt_als_textfeld():
    ergebnis = zaehle_datei(tabelle([p(r("eins"), textfeld(p("zwei drei")))]))
    assert summe(ergebnis, ["tabelle"])["woerter"] == 1
    assert summe(ergebnis, ["textfeld"])["woerter"] == 2


def test_textfeld_zerteilt_das_wort_nicht():
    assert woerter(p(r("Wort"), textfeld(p("Kasten")), r("teil")), herkunft="text") == 1


def test_ueberschrift_in_tabelle_ist_kein_kapitel():
    assert [a["art"] for a in zaehle_datei(tabelle([h1("eins")]))] == ["vorspann"]


def test_ueberschrift_ohne_text_bleibt_sichtbar():
    assert [(a["art"], a["titel"]) for a in zaehle_datei(h1(), p("eins"))] == [("kapitel", "")]


def test_titel_ohne_geloeschten_text():
    assert zaehle_datei(h1(r("Mein "), geloescht("altes "), r("Kapitel")))[0]["titel"] == "Mein Kapitel"


def test_lead_endet_beim_naechsten_kapitel():
    ergebnis = zaehle_datei(h1("A"), lead("Quellen"), p("eins"), h1("B"), p("zwei"))
    assert [a["art"] for a in ergebnis] == ["kapitel", "lead", "kapitel"]


def test_stil_wird_am_namen_erkannt():
    """Ein englisches Word nennt die Kennung «Heading1», ein deutsches «berschrift1»."""
    teile = {n: x.replace(f'"{UEBERSCHRIFT}"', '"Heading1"') for n, x in docx_teile(h1("eins")).items()}
    assert [a["art"] for a in zaehle(lies(paket(teile), "a.docx"))] == ["kapitel"]


def test_strict_format():
    """Word kann auch im Format «Strict Open XML» speichern, mit anderen Namensräumen."""
    teile = {n: x.replace(W, "http://purl.oclc.org/ooxml/wordprocessingml/main")
             for n, x in docx_teile(h1("eins"), p("zwei")).items()}
    ergebnis = zaehle(lies(paket(teile), "a.docx"))
    assert [a["titel"] for a in ergebnis] == ["eins"]
    assert summe(ergebnis)["woerter"] == 2


# --- Versteckter Text (in Word: Schriftart, «Ausgeblendet») ---
# Die erwarteten Werte sind mit Word 16.0 gemessen, nicht mit der App berechnet.

VERSTECKENDE_STILE = (
    '<w:style w:type="paragraph" w:styleId="AbsatzWeg"><w:name w:val="AbsatzWeg"/><w:rPr><w:vanish/></w:rPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="Geerbt"><w:name w:val="Geerbt"/><w:basedOn w:val="AbsatzWeg"/></w:style>'
    '<w:style w:type="character" w:styleId="ZeichenWeg"><w:name w:val="ZeichenWeg"/><w:rPr><w:vanish/></w:rPr></w:style>'
    '<w:style w:type="paragraph" w:styleId="Kreis1"><w:name w:val="Kreis1"/><w:basedOn w:val="Kreis2"/></w:style>'
    '<w:style w:type="paragraph" w:styleId="Kreis2"><w:name w:val="Kreis2"/><w:basedOn w:val="Kreis1"/></w:style>'
    "</w:styles>"
)


def mit_eigenschaft(text, eigenschaft="<w:vanish/>"):
    return f'<w:r><w:rPr>{eigenschaft}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def zaehle_mit_stilen(*koerper, **optionen):
    teile = docx_teile(*koerper, **optionen)
    teile["word/styles.xml"] = teile["word/styles.xml"].replace("</w:styles>", VERSTECKENDE_STILE)
    return zaehle(lies(paket(teile), "a.docx"))


@pytest.mark.parametrize("eigenschaft, erwartet", [
    ("<w:vanish/>", (1, 5, 4, 1)),
    ('<w:vanish w:val="0"/>', (2, 9, 8, 1)),  # ausdrücklich sichtbar
    ("<w:webHidden/>", (2, 9, 8, 1)),  # nur in der Webansicht versteckt, z. B. im Inhaltsverzeichnis
    ('<w:rStyle w:val="ZeichenWeg"/>', (1, 5, 4, 1)),
    ('<w:rStyle w:val="ZeichenWeg"/><w:vanish w:val="0"/>', (2, 9, 8, 1)),
])
def test_versteckter_text(eigenschaft, erwartet):
    zahlen = summe(zaehle_mit_stilen(p(r("eins "), mit_eigenschaft("zwei", eigenschaft))))
    assert tuple(zahlen.values()) == erwartet


@pytest.mark.parametrize("absatz, erwartet", [
    (p("zwei", stil="AbsatzWeg"), (2, 8, 8, 2)),
    (p("zwei", stil="Geerbt"), (2, 8, 8, 2)),
    (p(mit_eigenschaft("zwei", '<w:rStyle w:val="ZeichenWeg"/>'), stil="AbsatzWeg"), (2, 12, 12, 2)),
    (p(mit_eigenschaft("zwei", '<w:vanish w:val="0"/>'), stil="AbsatzWeg"), (2, 12, 12, 2)),
])
def test_versteckt_durch_formatvorlage(absatz, erwartet):
    zahlen = summe(zaehle_mit_stilen(p("eins"), absatz, p("drei")))
    assert tuple(zahlen.values()) == erwartet


def test_vorlagen_im_kreis_blockieren_nicht():
    assert summe(zaehle_mit_stilen(p("eins", stil="Kreis1")))["woerter"] == 1


def test_verstecktes_absatzende_verbindet():
    versteckt = p("Haus").replace("<w:pPr>", "<w:pPr><w:rPr><w:vanish/></w:rPr>")
    zahlen = summe(zaehle_datei(versteckt, p("tuer")))
    assert tuple(zahlen.values()) == (1, 8, 8, 1)


def test_verstecktes_wort_im_titel():
    assert zaehle_datei(h1(r("Mein "), mit_eigenschaft("geheimes "), r("Kapitel")))[0]["titel"] == "Mein Kapitel"


def test_fussnote_mit_versteckter_ziffer_zaehlt():
    ziffer = '<w:r><w:rPr><w:vanish/></w:rPr><w:footnoteReference w:id="2"/></w:r>'
    assert woerter(p(r("eins"), ziffer), fussnoten={2: "zwei"}) == 2


def test_verstecktes_feld_verschluckt_den_rest_nicht():
    """Word versteckt oft nur den Anfang eines Feldes, zum Beispiel bei Verweisen."""
    def zeichen(art, versteckt=False):
        eigenschaft = "<w:rPr><w:vanish/></w:rPr>" if versteckt else ""
        return run(f'{eigenschaft}<w:fldChar w:fldCharType="{art}"/>')

    feld = zeichen("begin") + run("<w:instrText>REF x</w:instrText>") + zeichen("separate") + r("Ziel") + zeichen("end", True)
    assert woerter(p(feld), p("eins zwei")) == 3
    feld = zeichen("begin", True) + r("Anweisung") + zeichen("separate", True) + r("Ziel") + zeichen("end")
    assert woerter(p(feld), p("eins zwei")) == 3
