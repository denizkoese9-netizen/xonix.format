"""Webseite des Wortzählers."""

import io
import os

from flask import Flask, Request, jsonify, render_template, request

from .docx_lesen import MAX_DATEI, ZU_GROSS, DateiFehler, lies
from .zaehlung import zaehle


class AnfrageImSpeicher(Request):
    """Hält hochgeladene Dateien im Arbeitsspeicher.

    Ohne diese Anpassung legt Flask grössere Dateien vorübergehend auf der
    Festplatte ab. Der Auftrag verlangt, dass nie etwas gespeichert wird.
    """

    def _get_file_stream(self, total_content_length, content_type, filename=None, content_length=None):
        return io.BytesIO()


def create_app():
    app = Flask(__name__)
    app.request_class = AnfrageImSpeicher
    # Etwas Reserve für die Verpackung der Anfrage. Die Datei selbst prüft lies().
    app.config["MAX_CONTENT_LENGTH"] = MAX_DATEI + 64 * 1024
    version = os.environ.get("APP_VERSION", "lokal")

    @app.get("/")
    def startseite():
        return render_template("index.html", version=version)

    @app.post("/api/zaehlen")
    def zaehlen():
        datei = request.files.get("datei")
        if datei is None or not datei.filename:
            return jsonify(fehler="Es ist keine Datei angekommen."), 400
        abschnitte = zaehle(lies(datei.read(), datei.filename))
        return jsonify(dateiname=datei.filename, abschnitte=abschnitte)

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
        if request.path.startswith("/api/"):
            antwort.headers["Cache-Control"] = "no-store"
        return antwort

    return app
