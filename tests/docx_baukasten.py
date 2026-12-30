"""Baut kleine Word-Dateien direkt aus XML.

Bewusst ohne Word und ohne fertige Bibliothek: So ist jedes Detail festgelegt,
zum Beispiel wie ein Wort auf mehrere Teile aufgeteilt ist.
"""

import io
import zipfile
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PAKET = "http://schemas.openxmlformats.org/package/2006"
INHALT = "application/vnd.openxmlformats-officedocument.wordprocessingml"

NAMENSRAEUME = (
    f'xmlns:w="{W}" xmlns:r="{R}" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
    'xmlns:v="urn:schemas-microsoft-com:vml"'
)
XML_KOPF = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
AENDERUNG = 'w:author="Test" w:date="2026-12-30T10:00:00Z"'

# Kennungen wie in einem deutschen Word. Massgebend ist der Name in w:name.
UEBERSCHRIFT = "berschrift1"
LEAD = "Lead"


# --- Bausteine im Absatz ---------------------------------------------------

def r(text):
    """Ein Textstück (in Word «Run»)."""
    return f'<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def geloescht(text, nr=900):
    return (
        f'<w:del w:id="{nr}" {AENDERUNG}><w:r>'
        f'<w:delText xml:space="preserve">{escape(text)}</w:delText></w:r></w:del>'
    )


def eingefuegt(text, nr=950):
    return f'<w:ins w:id="{nr}" {AENDERUNG}>{r(text)}</w:ins>'


def fussnote(nr):
    return f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="{nr}"/></w:r>'


def endnote(nr):
    return f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:endnoteReference w:id="{nr}"/></w:r>'


def behaelter(*inhalt, platzhalter=False):
    """Inhaltssteuerelement (w:sdt)."""
    eigenschaften = "<w:showingPlcHdr/>" if platzhalter else ""
    return f"<w:sdt><w:sdtPr>{eigenschaften}</w:sdtPr><w:sdtContent>{''.join(inhalt)}</w:sdtContent></w:sdt>"


def textfeld(*absaetze, nr=1):
    """Textfeld wie in Word: einmal modern, einmal als Ersatz für alte Versionen.

    Derselbe Text steht also doppelt in der Datei und darf nur einmal zählen.
    """
    inhalt = f"<w:txbxContent>{''.join(absaetze)}</w:txbxContent>"
    return (
        "<w:r><mc:AlternateContent>"
        '<mc:Choice Requires="wps"><w:drawing>'
        '<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="1" '
        'behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
        '<wp:simplePos x="0" y="0"/>'
        '<wp:positionH relativeFrom="column"><wp:posOffset>2500000</wp:posOffset></wp:positionH>'
        '<wp:positionV relativeFrom="paragraph"><wp:posOffset>300000</wp:posOffset></wp:positionV>'
        '<wp:extent cx="2500000" cy="900000"/><wp:wrapSquare wrapText="bothSides"/>'
        f'<wp:docPr id="{nr}" name="Textfeld {nr}"/>'
        '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
        '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr>'
        '<a:xfrm><a:off x="0" y="0"/><a:ext cx="2500000" cy="900000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        '<a:ln w="9525"><a:solidFill><a:srgbClr val="000000"/></a:solidFill></a:ln></wps:spPr>'
        f"<wps:txbx>{inhalt}</wps:txbx><wps:bodyPr/></wps:wsp></a:graphicData></a:graphic>"
        "</wp:anchor></w:drawing></mc:Choice>"
        '<mc:Fallback><w:pict><v:shape style="width:200pt;height:70pt">'
        f"<v:textbox>{inhalt}</v:textbox></v:shape></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r>"
    )


# --- Absätze und Tabellen --------------------------------------------------

def p(*inhalt, stil=None, marke_geloescht=False):
    """Ein Absatz. Einfacher Text darf direkt übergeben werden."""
    eigenschaften = f'<w:pStyle w:val="{stil}"/>' if stil else ""
    if marke_geloescht:
        eigenschaften += f'<w:rPr><w:del w:id="990" {AENDERUNG}/></w:rPr>'
    teile = "".join(t if t.startswith("<") else r(t) for t in inhalt)
    return f"<w:p><w:pPr>{eigenschaften}</w:pPr>{teile}</w:p>"


def h1(*inhalt):
    return p(*inhalt, stil=UEBERSCHRIFT)


def lead(*inhalt):
    return p(*inhalt, stil=LEAD)


def tabelle(*zeilen):
    """Jede Zeile ist eine Liste von Zellen: Text oder fertige Absätze."""
    breite = 9000 // len(zeilen[0])
    xml = '<w:tbl><w:tblPr><w:tblStyle w:val="Tabellenraster"/><w:tblW w:w="0" w:type="auto"/></w:tblPr><w:tblGrid>'
    xml += f'<w:gridCol w:w="{breite}"/>' * len(zeilen[0]) + "</w:tblGrid>"
    for zeile in zeilen:
        xml += "<w:tr>"
        for zelle in zeile:
            absatz = zelle if zelle.startswith("<w:p>") else p(zelle)
            xml += f'<w:tc><w:tcPr><w:tcW w:w="{breite}" w:type="dxa"/></w:tcPr>{absatz}</w:tc>'
        xml += "</w:tr>"
    return xml + "</w:tbl>"


# --- Ganze Datei -----------------------------------------------------------

STILE = f"""{XML_KOPF}<w:styles {NAMENSRAEUME}>
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="22"/><w:lang w:val="de-CH"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="160"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Standard"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="{UEBERSCHRIFT}"><w:name w:val="heading 1"/><w:basedOn w:val="Standard"/><w:next w:val="Standard"/><w:qFormat/>
<w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:customStyle="1" w:styleId="{LEAD}"><w:name w:val="Lead"/><w:basedOn w:val="Standard"/><w:next w:val="Standard"/><w:qFormat/>
<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>
<w:style w:type="table" w:default="1" w:styleId="NormaleTabelle"><w:name w:val="Normal Table"/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/></w:tblPr></w:style>
<w:style w:type="table" w:styleId="Tabellenraster"><w:name w:val="Table Grid"/><w:basedOn w:val="NormaleTabelle"/><w:tblPr><w:tblBorders>
<w:top w:val="single" w:sz="4"/><w:left w:val="single" w:sz="4"/><w:bottom w:val="single" w:sz="4"/><w:right w:val="single" w:sz="4"/>
<w:insideH w:val="single" w:sz="4"/><w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr></w:style>
</w:styles>"""

# Kapitel automatisch nummerieren: 1, 2, 3 ...
STILE_NUMMERIERT = STILE.replace("<w:keepNext/>", '<w:keepNext/><w:numPr><w:numId w:val="1"/></w:numPr>')

NUMMERN = f"""{XML_KOPF}<w:numbering {NAMENSRAEUME}><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="multilevel"/>
<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="432" w:hanging="432"/></w:pPr></w:lvl>
</w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>"""


def _notizen(art, texte):
    """footnotes.xml oder endnotes.xml. 0 und 1 sind die Trennlinien von Word."""
    xml = f"{XML_KOPF}<w:{art}s {NAMENSRAEUME}>"
    xml += f'<w:{art} w:type="separator" w:id="0"><w:p><w:r><w:separator/></w:r></w:p></w:{art}>'
    xml += f'<w:{art} w:type="continuationSeparator" w:id="1"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:{art}>'
    for nr, text in texte.items():
        marke = f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:{art}Ref/></w:r>'
        xml += f'<w:{art} w:id="{nr}">{p(marke, r(text))}</w:{art}>'
    return xml + f"</w:{art}s>"


def paket(teile):
    """Packt Namen und Inhalte als ZIP. Feste Zeit, damit die Datei immer gleich ist."""
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as archiv:
        for name, inhalt in teile.items():
            eintrag = zipfile.ZipInfo(name, date_time=(2026, 12, 30, 12, 0, 0))
            eintrag.compress_type = zipfile.ZIP_DEFLATED
            eintrag.create_system = 0
            archiv.writestr(eintrag, inhalt)
    return puffer.getvalue()


def docx_teile(*koerper, fussnoten=None, endnoten=None, kopfzeile=None, fusszeile=None,
               nummeriert=False):
    """Alle Teile einer Word-Datei als Wörterbuch, damit Tests einzelne austauschen können."""
    teile = {}
    typen = {"document": "document.main", "styles": "styles", "numbering": "numbering"}
    abschnitt = ""
    if fussnoten:
        teile["word/footnotes.xml"] = _notizen("footnote", fussnoten)
        typen["footnotes"] = "footnotes"
    if endnoten:
        teile["word/endnotes.xml"] = _notizen("endnote", endnoten)
        typen["endnotes"] = "endnotes"
    for kurz, wort, text in (("hdr", "header", kopfzeile), ("ftr", "footer", fusszeile)):
        if text:
            teile[f"word/{wort}1.xml"] = f"{XML_KOPF}<w:{kurz} {NAMENSRAEUME}>{p(text)}</w:{kurz}>"
            typen[f"{wort}1"] = wort
            abschnitt += f'<w:{wort}Reference w:type="default" r:id="r_{wort}1"/>'

    teile["word/document.xml"] = (
        f"{XML_KOPF}<w:document {NAMENSRAEUME}><w:body>{''.join(koerper)}"
        f'<w:sectPr>{abschnitt}<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1417" w:right="1417" w:bottom="1134" w:left="1417" w:header="708" w:footer="708" w:gutter="0"/>'
        "</w:sectPr></w:body></w:document>"
    )
    teile["word/styles.xml"] = STILE_NUMMERIERT if nummeriert else STILE
    teile["word/numbering.xml"] = NUMMERN

    verweise = "".join(
        f'<Relationship Id="r_{name}" Type="{R}/{name.rstrip("1")}" Target="{name}.xml"/>'
        for name in typen
        if name != "document"
    )
    teile["word/_rels/document.xml.rels"] = (
        f'{XML_KOPF}<Relationships xmlns="{PAKET}/relationships">{verweise}</Relationships>'
    )
    arten = "".join(
        f'<Override PartName="/word/{name}.xml" ContentType="{INHALT}.{typ}+xml"/>'
        for name, typ in typen.items()
    )
    kopf = {
        "[Content_Types].xml": (
            f'{XML_KOPF}<Types xmlns="{PAKET}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Default Extension="xml" ContentType="application/xml"/>{arten}</Types>'
        ),
        "_rels/.rels": (
            f'{XML_KOPF}<Relationships xmlns="{PAKET}/relationships">'
            f'<Relationship Id="r1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>'
        ),
    }
    return kopf | teile


def docx(*koerper, **optionen):
    return paket(docx_teile(*koerper, **optionen))
