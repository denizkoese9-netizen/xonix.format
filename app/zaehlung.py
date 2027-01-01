"""Zählt Wörter, Zeichen und Absätze einer Word-Datei.

Das Ergebnis ist nach Abschnitt und Herkunft getrennt. So kann der Browser
Tabellen, Notizen, Textfelder und Kapitel an- und abwählen, ohne die Datei
nochmals hochzuladen.
"""

from functools import lru_cache

from lxml import etree

from .docx_lesen import ZU_UMFANGREICH, DateiFehler

HERKUENFTE = ("text", "tabelle", "notiz", "textfeld")
MASSE = ("woerter", "zeichen", "zeichen_ohne", "absaetze")

# Word kennt zwei Schreibweisen für dieselben Namensräume (normal und «Strict»).
_KURZ = {
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main": "w",
    "http://purl.oclc.org/ooxml/wordprocessingml/main": "w",
    "http://schemas.openxmlformats.org/officeDocument/2006/math": "m",
    "http://purl.oclc.org/ooxml/officeDocument/math": "m",
    "http://schemas.openxmlformats.org/markup-compatibility/2006": "mc",
}

# Diese Teile enthalten keinen sichtbaren Text oder als gelöscht markierten Text.
# Alles andere wird durchsucht, auch Unbekanntes. So gehen Links, eingefügter
# Text und Inhaltssteuerelemente nicht vergessen.
_UEBERSPRINGEN = {
    "w:del", "w:moveFrom", "w:delText", "w:delInstrText", "w:instrText",
    "w:rPr", "w:pPr", "w:sdtPr", "w:sdtEndPr", "w:tblPr", "w:tblGrid",
    "w:trPr", "w:tcPr", "w:sectPr", "w:rt",
}

_SEITENUMBRUCH = "\f"  # trennt Wörter, zählt aber nicht als Zeichen (wie in Word)
_MAX_TITEL = 200
_MAX_ABSCHNITTE = 2000


def _name(element):
    """Kurzname wie «w:p», unabhängig von der Schreibweise des Namensraums."""
    return _kurzname(element.tag)


@lru_cache(maxsize=1024)
def _kurzname(tag):
    q = etree.QName(tag)
    kurz = _KURZ.get(q.namespace)
    return f"{kurz}:{q.localname}" if kurz else q.localname


def _attribut(element, name):
    """Liest ein w:-Attribut in beiden Schreibweisen."""
    for schluessel, wert in element.attrib.items():
        q = etree.QName(schluessel)
        if q.localname == name and _KURZ.get(q.namespace) == "w":
            return wert
    return None


def _kind(element, name):
    if element is None:
        return None
    return next((k for k in element if _name(k) == name), None)


def _stil_arten(stile):
    """Ordnet Stil-Kennungen zu: {Kennung: "kapitel" oder "lead"}.

    Massgebend ist der Name, denn die Kennung hängt von der Sprache von Word ab.
    Word speichert «Überschrift 1» in jeder Sprache als «heading 1».
    """
    arten = {}
    if stile is None:
        return {"Heading1": "kapitel", "berschrift1": "kapitel", "Lead": "lead"}
    for stil in stile:
        if _name(stil) != "w:style" or _attribut(stil, "type") != "paragraph":
            continue
        name = _kind(stil, "w:name")
        text = (_attribut(name, "val") or "").strip().casefold() if name is not None else ""
        if text in ("heading 1", "überschrift 1"):
            arten[_attribut(stil, "styleId")] = "kapitel"
        elif text == "lead":
            arten[_attribut(stil, "styleId")] = "lead"
    return arten


def _vanish(eigenschaften):
    """Schriftmerkmal «Ausgeblendet»: True, False oder None (nicht festgelegt)."""
    merkmal = _kind(eigenschaften, "w:vanish")
    if merkmal is None:
        return None
    return _attribut(merkmal, "val") in (None, "1", "true", "on")


def _versteckte_stile(stile):
    """Welche Formatvorlagen Text verstecken: ({Kennung: True/False}, Standardvorlage)."""
    eigene, basis, standard = {}, {}, None
    for stil in stile if stile is not None else ():
        if _name(stil) != "w:style":
            continue
        kennung = _attribut(stil, "styleId")
        eigene[kennung] = _vanish(_kind(stil, "w:rPr"))
        vorlage = _kind(stil, "w:basedOn")
        basis[kennung] = _attribut(vorlage, "val") if vorlage is not None else None
        if _attribut(stil, "type") == "paragraph" and _attribut(stil, "default") in ("1", "true", "on"):
            standard = kennung

    def geerbt(kennung):
        for _ in range(50):  # Grenze gegen Vorlagen, die im Kreis aufeinander verweisen
            if eigene.get(kennung) is not None:
                return eigene[kennung]
            kennung = basis.get(kennung)
        return False

    return {kennung: geerbt(kennung) for kennung in eigene}, standard


def zaehle_text(text):
    """Zahlen für einen einzelnen Absatz."""
    woerter = text.split()
    return {
        "woerter": len(woerter) + 1,
        "zeichen": len(text.replace(_SEITENUMBRUCH, "")),
        "zeichen_ohne": sum(map(len, woerter)),
        "absaetze": 1 if woerter else 0,
    }


class _Strang:
    """Ein zusammenhängender Text: das Dokument, eine Notiz oder ein Textfeld."""

    def __init__(self, herkunft):
        self.herkunft = herkunft
        self.teile = []
        self.felder = []  # offene Word-Felder, True = wir stehen in der Anweisung
        self.anweisungen = 0  # wie viele davon in der Anweisung stehen
        self.stil_versteckt = False  # die Formatvorlage des Absatzes versteckt den Text

    def schreibe(self, text):
        if text and not self.anweisungen:
            self.teile.append(text)


class _Zaehler:
    def __init__(self, teile):
        self.stile = _stil_arten(teile.stile)
        self.versteckt, self.standardstil = _versteckte_stile(teile.stile)
        self.abschnitte = [self._abschnitt("vorspann")]
        self.notizen = {}
        for wurzel in teile.notizen:
            for notiz in wurzel:
                self.notizen[_name(notiz), _attribut(notiz, "id")] = notiz

    @staticmethod
    def _abschnitt(art):
        return {
            "art": art,
            "titel": "",
            "zahlen": {h: dict.fromkeys(MASSE, 0) for h in HERKUENFTE},
        }

    def gehe(self, element, strang):
        for kind in element:
            name = _name(kind)
            if name in _UEBERSPRINGEN:
                continue
            behandeln = self._AKTIONEN.get(name)
            if behandeln:
                behandeln(self, kind, strang)
            else:
                self.gehe(kind, strang)

    # --- Text ---

    def _ist_versteckt(self, eigenschaften, strang):
        """Wie Word: Direkte Formatierung gewinnt. Sonst heben sich eine versteckende
        Absatz- und eine versteckende Zeichenvorlage gegenseitig auf."""
        direkt = _vanish(eigenschaften)
        if direkt is not None:
            return direkt
        stil = _kind(eigenschaften, "w:rStyle")
        zeichenstil = self.versteckt.get(_attribut(stil, "val"), False) if stil is not None else False
        return zeichenstil != strang.stil_versteckt

    def _textstueck(self, element, strang):
        if not self._ist_versteckt(_kind(element, "w:rPr"), strang):
            self.gehe(element, strang)
            return
        for kind in element:
            name = _name(kind)
            if name == "w:fldChar":  # sonst gerät der Überblick über offene Felder durcheinander
                self._feld(kind, strang)
            elif name in ("w:footnoteReference", "w:endnoteReference"):
                self._notiz(kind, strang)  # Word zählt den Text der Notiz trotzdem

    def _text(self, element, strang):
        strang.schreibe(element.text)

    def _tabulator(self, element, strang):
        strang.schreibe("\t")

    def _umbruch(self, element, strang):
        seite = _attribut(element, "type") in ("page", "column")
        strang.schreibe(_SEITENUMBRUCH if seite else "\n")

    def _bindestrich(self, element, strang):
        strang.schreibe("-")

    def _symbol(self, element, strang):
        strang.schreibe("\u25a1")  # Platzhalter, zählt als ein Zeichen

    def _feld(self, element, strang):
        """Felder haben eine Anweisung (unsichtbar) und ein Ergebnis (sichtbar)."""
        art = _attribut(element, "fldCharType")
        if art == "begin":
            strang.felder.append(True)
            strang.anweisungen += 1
        elif strang.felder and art == "separate":
            strang.anweisungen -= strang.felder[-1]
            strang.felder[-1] = False
        elif strang.felder and art == "end":
            strang.anweisungen -= strang.felder.pop()

    # --- Aufbau ---

    def _absatz(self, element, strang):
        eigenschaften = _kind(element, "w:pPr")
        marke = _kind(eigenschaften, "w:rPr")
        # Ist das Absatzende gelöscht, gehört der Text zum nächsten Absatz.
        verbunden = _kind(marke, "w:del") is not None or _kind(marke, "w:moveFrom") is not None

        stil = _kind(eigenschaften, "w:pStyle")
        kennung = _attribut(stil, "val") if stil is not None else self.standardstil
        art = self.stile.get(kennung)
        strang.stil_versteckt = self.versteckt.get(kennung, False)
        # Kapitel beginnen nur im Fliesstext, nicht in Tabellen oder Textfeldern.
        beginnt = art and strang.herkunft == "text" and not verbunden
        if beginnt:
            if len(self.abschnitte) > _MAX_ABSCHNITTE:
                raise DateiFehler(ZU_UMFANGREICH)
            self.abschnitte.append(self._abschnitt(art))

        self.gehe(element, strang)
        if beginnt:
            self.abschnitte[-1]["titel"] = " ".join("".join(strang.teile).split())[:_MAX_TITEL]
        # Auch ein verstecktes Absatzende verbindet mit dem nächsten Absatz.
        if not verbunden and not self._ist_versteckt(marke, strang):
            self._abschliessen(strang)

    def _abschliessen(self, strang):
        if not strang.teile:
            return
        zahlen = zaehle_text("".join(strang.teile))
        strang.teile.clear()
        summe = self.abschnitte[-1]["zahlen"][strang.herkunft]
        for mass, wert in zahlen.items():
            summe[mass] += wert

    def _tabelle(self, element, strang):
        self._abschliessen(strang)
        vorher = strang.herkunft
        if vorher == "text":
            strang.herkunft = "tabelle"
        self.gehe(element, strang)
        strang.herkunft = vorher

    def _zelle(self, element, strang):
        self.gehe(element, strang)
        self._abschliessen(strang)

    def _eigener_strang(self, element, herkunft):
        strang = _Strang(herkunft)
        self.gehe(element, strang)
        self._abschliessen(strang)

    def _textfeld(self, element, strang):
        # In einer Fussnote bleibt der Text eine Notiz, sonst zählt er als Textfeld.
        self._eigener_strang(element, "notiz" if strang.herkunft == "notiz" else "textfeld")

    def _notiz(self, element, strang):
        art = _name(element).removesuffix("Reference")
        # pop: Jede Notiz zählt genau einmal, auch wenn eine Datei sie oft verlangt.
        notiz = self.notizen.pop((art, _attribut(element, "id")), None)
        if notiz is not None:
            self._eigener_strang(notiz, "notiz")

    def _doppelt(self, element, strang):
        """Word legt Textfelder doppelt ab (neu und als Ersatz). Nur eines zählt."""
        wahl = _kind(element, "mc:Choice")
        if wahl is None:
            wahl = _kind(element, "mc:Fallback")
        if wahl is not None:
            self.gehe(wahl, strang)

    _AKTIONEN = {
        "w:r": _textstueck,
        "m:r": _textstueck,
        "w:t": _text,
        "m:t": _text,
        "w:tab": _tabulator,
        "w:ptab": _tabulator,
        "w:br": _umbruch,
        "w:cr": _umbruch,
        "w:noBreakHyphen": _bindestrich,
        "w:sym": _symbol,
        "w:fldChar": _feld,
        "w:p": _absatz,
        "w:tbl": _tabelle,
        "w:tc": _zelle,
        "w:txbxContent": _textfeld,
        "w:footnoteReference": _notiz,
        "w:endnoteReference": _notiz,
        "mc:AlternateContent": _doppelt,
    }


def zaehle(teile):
    """Zählt alle Abschnitte. Titel gehen an den Browser, aber nie in Logs."""
    zaehler = _Zaehler(teile)
    strang = _Strang("text")
    zaehler.gehe(teile.dokument, strang)
    zaehler._abschliessen(strang)

    erster, *kapitel = zaehler.abschnitte
    if any(erster["zahlen"][h][m] for h in HERKUENFTE for m in MASSE):
        return [erster, *kapitel]
    return kapitel


def summe(abschnitte, herkuenfte=HERKUENFTE, arten=("vorspann", "kapitel", "lead")):
    """Zählt die gewählten Abschnitte zusammen. Vorgabe ist «Alle»."""
    return {
        m: sum(a["zahlen"][h][m] for a in abschnitte if a["art"] in arten for h in herkuenfte)
        for m in MASSE
    }
