"""Webseite des Wortzählers."""

import io
import os
import secrets

from flask import Flask, Request, jsonify, render_template, request

from .docx_lesen import MAX_DATEI, ZU_GROSS, DateiFehler, lies
from .verlauf import ANZAHL, Verlauf, VerlaufFehler
from .zaehlung import HERKUENFTE, MASSE, zaehle

COOKIE = "kennung"
_EIN_JAHR = 365 * 24 * 60 * 60


class AnfrageImSpeicher(Request):
    """Hält hochgeladene Dateien im Arbeitsspeicher.

    Ohne diese Anpassung legt Flask grössere Dateien vorübergehend auf der
    Festplatte ab. Der Auftrag verlangt, dass nie etwas gespeichert wird.
    """

    def _get_file_stream(self, total_content_length, content_type, filename=None, content_length=None):
        return io.BytesIO()


def gesamt(abschnitte):
    """Zahlen des ganzen Dokuments, alle Schalter auf «ein»."""
    return {m: sum(a["zahlen"][h][m] for a in abschnitte for h in HERKUENFTE) for m in MASSE}


def create_app(verlauf=None):
    if verlauf is None and os.environ.get("DB_HOST"):
        verlauf = Verlauf(os.environ["DB_HOST"], os.environ["DB_PASSWORT_DATEI"])

    app = Flask(__name__)
    app.request_class = AnfrageImSpeicher
    # Etwas Reserve für die Verpackung der Anfrage. Die Datei selbst prüft lies().
    app.config["MAX_CONTENT_LENGTH"] = MAX_DATEI + 64 * 1024
    version = os.environ.get("APP_VERSION", "lokal")

    @app.get("/")
    def startseite():
        return render_template("index.html", version=version, verlauf=verlauf is not None, anzahl=ANZAHL)

    @app.post("/api/zaehlen")
    def zaehlen():
        datei = request.files.get("datei")
        if datei is None or not datei.filename:
            return jsonify(fehler="Es ist keine Datei angekommen."), 400
        abschnitte = zaehle(lies(datei.read(), datei.filename))
        if verlauf is None:
            return jsonify(dateiname=datei.filename, abschnitte=abschnitte)

        # Die Zahlen kommen auch dann, wenn die Datenbank gerade nicht läuft.
        kennung = request.cookies.get(COOKIE) or secrets.token_urlsafe(32)
        try:
            verlauf.speichere(kennung, datei.filename, gesamt(abschnitte))
            gespeichert = True
        except VerlaufFehler:
            gespeichert = False
        antwort = jsonify(dateiname=datei.filename, abschnitte=abschnitte, gespeichert=gespeichert)
        if gespeichert:
            antwort.set_cookie(COOKIE, kennung, max_age=_EIN_JAHR, httponly=True, secure=True, samesite="Strict")
        return antwort

    @app.get("/health")
    def health():
        try:
            if verlauf is None:
                raise VerlaufFehler
            verlauf.pruefe()
        except VerlaufFehler:
            return jsonify(status="fehler", datenbank="nicht erreichbar"), 503
        return jsonify(status="ok", datenbank="ok")

    if verlauf is not None:
        @app.get("/api/verlauf")
        def verlauf_zeigen():
            kennung = request.cookies.get(COOKIE)
            return jsonify(eintraege=verlauf.liste(kennung) if kennung else [])

        @app.delete("/api/verlauf")
        @app.delete("/api/verlauf/<int:nr>")
        def verlauf_loeschen(nr=None):
            if kennung := request.cookies.get(COOKIE):
                verlauf.loesche(kennung, nr)
            return "", 204

    @app.errorhandler(VerlaufFehler)
    def verlauf_gestoert(fehler):
        return jsonify(fehler="Der Verlauf ist gerade nicht erreichbar."), 503

    @app.errorhandler(DateiFehler)
    def datei_abgelehnt(fehler):
        return jsonify(fehler=str(fehler)), 400

    @app.errorhandler(413)
    def zu_gross(fehler):
        return jsonify(fehler=ZU_GROSS), 413

    @app.errorhandler(500)
    def unerwartet(fehler):
        return jsonify(fehler="Beim Zählen ist ein Fehler passiert. Das liegt an der App, nicht an dir."), 500

    @app.after_request
    def sicherheitskopf(antwort):
        # Der Browser darf nur Inhalte von dieser Seite laden, keine fremden Server.
        antwort.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
            "img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        )
        antwort.headers["X-Content-Type-Options"] = "nosniff"
        antwort.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/") or request.path == "/health":
            antwort.headers["Cache-Control"] = "no-store"
        return antwort

    return app
