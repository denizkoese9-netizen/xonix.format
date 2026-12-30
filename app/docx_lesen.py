"""Öffnet eine hochgeladene Word-Datei sicher und nur im Arbeitsspeicher.

Eine .docx-Datei ist ein ZIP-Archiv mit XML-Dateien. Beides kommt von Fremden,
darum wird hier alles begrenzt und geprüft, bevor gezählt wird.
"""

import io
import posixpath
import zipfile
import zlib
from dataclasses import dataclass, field

from lxml import etree

MAX_DATEI = 10 * 1024 * 1024
# Grenze für das entpackte XML, das wir lesen (Schutz gegen ZIP-Bomben).
# Bilder zählen nicht dazu, die werden gar nicht entpackt.
MAX_ENTPACKT = 40 * 1024 * 1024
# Viele winzige XML-Elemente brauchen viel mehr Speicher als ihr Text.
MAX_KLAMMERN = 2_000_000
MAX_EINTRAEGE = 5000

OLE_KENNUNG = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
KENNWORT_KENNUNG = "EncryptedPackage".encode("utf-16-le")
WORD_ALT_KENNUNG = "WordDocument".encode("utf-16-le")

ZU_GROSS = "Die Datei ist grösser als 10 MB. Tipp: In Word die Bilder komprimieren und neu speichern."
NUR_DOCX = "Das ist keine Word-Datei im Format .docx. Bitte wähle eine Datei mit der Endung .docx."
KEIN_WORD = (
    "Die Datei endet auf .docx, ist aber kein gültiges Word-Dokument. "
    "Öffne sie in Word und speichere sie neu als .docx."
)
ALTES_FORMAT = (
    "Das alte Word-Format .doc wird nicht unterstützt. "
    "Öffne die Datei in Word und speichere sie als «Word-Dokument (.docx)»."
)
KENNWORT = "Die Datei ist mit einem Kennwort geschützt. Entferne das Kennwort in Word und versuche es nochmals."
BESCHAEDIGT = "Die Datei ist beschädigt und lässt sich nicht lesen. Öffne sie in Word und speichere sie neu."
ZU_UMFANGREICH = "Die Datei ist entpackt ungewöhnlich gross und wird aus Sicherheitsgründen nicht gelesen."
UNERLAUBT = "Die Datei enthält XML, das in Word-Dateien nicht erlaubt ist, und wird aus Sicherheitsgründen nicht gelesen."
LEER = "Die Datei ist leer (0 Byte)."


class DateiFehler(Exception):
    """Die Datei wird abgelehnt. Der Text ist für die Person am Bildschirm gedacht."""


@dataclass
class WordTeile:
    """Die Teile der Datei, die zum Zählen nötig sind."""

    dokument: etree._Element
    stile: etree._Element | None = None
    notizen: list = field(default_factory=list)  # Fussnoten und Endnoten


class _Archiv:
    """Liest einzelne Teile und führt Buch, wie viel schon entpackt wurde."""

    def __init__(self, daten):
        self.zip = zipfile.ZipFile(io.BytesIO(daten))
        eintraege = self.zip.infolist()
        if len(eintraege) > MAX_EINTRAEGE:
            raise DateiFehler(ZU_UMFANGREICH)
        self.eintraege = {e.filename: e for e in eintraege}
        self.rest = MAX_ENTPACKT
        self.klammern = 0

    def xml(self, name):
        eintrag = self.eintraege.get(name)
        if eintrag is None:
            return None
        if eintrag.flag_bits & 0x1:
            raise DateiFehler(KENNWORT)
        if eintrag.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise DateiFehler(BESCHAEDIGT)
        # Die Grössenangabe im ZIP kann gelogen sein. Darum wird beim Entpacken
        # selbst gezählt und höchstens ein Byte über der Grenze gelesen.
        with self.zip.open(eintrag) as strom:
            inhalt = strom.read(self.rest + 1)
        if len(inhalt) > self.rest:
            raise DateiFehler(ZU_UMFANGREICH)
        self.rest -= len(inhalt)
        self.klammern += inhalt.count(b"<")
        if self.klammern > MAX_KLAMMERN:
            raise DateiFehler(ZU_UMFANGREICH)
        return _parse(inhalt)

    def verweise(self, teil):
        """Liest, wo die weiteren Teile liegen: [(Art, Pfad), ...]."""
        ordner, datei = posixpath.split(teil)
        wurzel = self.xml(posixpath.join(ordner, "_rels", datei + ".rels"))
        if wurzel is None:
            return []
        gefunden = []
        for verweis in wurzel:
            if verweis.get("TargetMode") == "External":
                continue
            art = (verweis.get("Type") or "").rsplit("/", 1)[-1]
            ziel = posixpath.normpath(posixpath.join("/", ordner, verweis.get("Target") or ""))
            gefunden.append((art, ziel.lstrip("/")))
        return gefunden


def _parse(inhalt):
    parser = etree.XMLParser(
        resolve_entities=False,  # Entitäten nie einsetzen (XXE, «Billion Laughs»)
        load_dtd=False,
        no_network=True,
        huge_tree=False,  # begrenzt auch die Verschachtelung
        remove_comments=True,
        remove_pis=True,
    )
    wurzel = etree.fromstring(inhalt, parser)
    # Word schreibt nie eine DTD. Wer eine mitschickt, hat etwas anderes vor.
    if wurzel.getroottree().docinfo.internalDTD is not None:
        raise DateiFehler(UNERLAUBT)
    return wurzel


def lies(daten, dateiname):
    """Prüft die Datei und gibt die Teile zum Zählen zurück."""
    if not daten:
        raise DateiFehler(LEER)
    if len(daten) > MAX_DATEI:
        raise DateiFehler(ZU_GROSS)

    endung = posixpath.splitext(dateiname.lower())[1]
    if daten.startswith(OLE_KENNUNG):
        # Alte .doc-Dateien und Dateien mit Kennwort haben dieselbe Hülle.
        if KENNWORT_KENNUNG in daten:
            raise DateiFehler(KENNWORT)
        if endung == ".doc" or WORD_ALT_KENNUNG in daten:
            raise DateiFehler(ALTES_FORMAT)
        raise DateiFehler(KEIN_WORD if endung == ".docx" else NUR_DOCX)
    if endung == ".doc":
        raise DateiFehler(ALTES_FORMAT)
    if endung != ".docx":
        raise DateiFehler(NUR_DOCX)
    if not daten.startswith(b"PK"):
        raise DateiFehler(KEIN_WORD)

    try:
        return _lies_teile(_Archiv(daten))
    except (
        zipfile.BadZipFile,
        zlib.error,
        etree.XMLSyntaxError,
        EOFError,
        NotImplementedError,
        RuntimeError,
        ValueError,
        OSError,
    ):
        # Ohne Originalmeldung, denn sie könnte Text aus dem Dokument enthalten.
        raise DateiFehler(BESCHAEDIGT) from None


def _lies_teile(archiv):
    haupt = next((pfad for art, pfad in archiv.verweise("") if art == "officeDocument"), None)
    dokument = archiv.xml(haupt) if haupt else None
    if dokument is None or etree.QName(dokument).localname != "document":
        raise DateiFehler(KEIN_WORD)

    teile = WordTeile(dokument)
    gelesen = set()
    for art, pfad in archiv.verweise(haupt):
        if art not in ("styles", "footnotes", "endnotes") or art in gelesen:
            continue
        gelesen.add(art)
        wurzel = archiv.xml(pfad)
        if wurzel is None:
            continue
        if art == "styles":
            teile.stile = wurzel
        else:
            teile.notizen.append(wurzel)
    return teile
