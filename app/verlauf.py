"""Verlauf der Zählungen in PostgreSQL.

Gespeichert werden Dateiname, Zeitpunkt und Zahlen. Text und Kapiteltitel des
Dokuments kommen hier nie an.
"""

import hashlib
import logging
import pathlib
from contextlib import contextmanager

from .zaehlung import MASSE

ANZAHL = 50  # so viele Einträge zeigt die Seite
_MAX_DATEINAME = 255

# Nur ergänzen, nie löschen oder umbenennen: Bei einer Rückkehr zur letzten guten
# Version muss auch die ältere App mit der Tabelle zurechtkommen.
_TABELLE = """
SELECT pg_advisory_xact_lock(20261230);
CREATE TABLE IF NOT EXISTS zaehlungen (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    besitzer     TEXT NOT NULL,
    dateiname    TEXT NOT NULL,
    zeitpunkt    TIMESTAMPTZ NOT NULL DEFAULT now(),
    woerter      BIGINT NOT NULL,
    zeichen      BIGINT NOT NULL,
    zeichen_ohne BIGINT NOT NULL,
    absaetze     BIGINT NOT NULL
);
CREATE INDEX IF NOT EXISTS zaehlungen_besitzer ON zaehlungen (besitzer, id);
"""

_log = logging.getLogger(__name__)


class VerlaufFehler(Exception):
    """Die Datenbank ist nicht erreichbar oder lehnt die Anfrage ab."""


def _besitzer(kennung):
    """In der Datenbank steht nur die Prüfsumme der Cookie-Kennung.

    Wer die Datenbank liest, kann sich damit nicht als dieser Browser ausgeben.
    """
    return hashlib.sha256(kennung.encode("utf-8", "replace")).hexdigest()


class Verlauf:
    def __init__(self, host, passwort_datei):
        self._host = host
        self._passwort_datei = pathlib.Path(passwort_datei)
        self._tabelle_bereit = False

    @contextmanager
    def _verbinde(self):
        """Jede Anfrage verbindet neu. So erholt sich die App nach einem
        Neustart der Datenbank von selbst."""
        import psycopg  # erst hier: Ohne Datenbank läuft die App auch ohne psycopg

        try:
            with psycopg.connect(
                host=self._host,
                dbname="wortzaehler",
                user="wortzaehler",
                password=self._passwort_datei.read_text().strip(),
                connect_timeout=3,
            ) as verbindung:
                if not self._tabelle_bereit:
                    verbindung.execute(_TABELLE)
                    verbindung.commit()
                    self._tabelle_bereit = True
                yield verbindung
        except (psycopg.Error, OSError) as fehler:
            # Nur die Art des Fehlers. Der volle Text könnte Dateinamen enthalten.
            _log.warning("Datenbank: %s %s", type(fehler).__name__, getattr(fehler, "sqlstate", None) or "")
            raise VerlaufFehler from None

    def pruefe(self):
        """Für /health: Verbindung und Tabelle vorhanden?"""
        with self._verbinde() as verbindung:
            verbindung.execute("SELECT 1 FROM zaehlungen LIMIT 1")

    def speichere(self, kennung, dateiname, zahlen):
        name = dateiname.replace("\x00", "")[:_MAX_DATEINAME]
        with self._verbinde() as verbindung:
            verbindung.execute(
                "INSERT INTO zaehlungen (besitzer, dateiname, woerter, zeichen, zeichen_ohne, absaetze)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (_besitzer(kennung), name, *(zahlen[mass] for mass in MASSE)),
            )

    def liste(self, kennung):
        with self._verbinde() as verbindung:
            zeilen = verbindung.execute(
                "SELECT id, dateiname, zeitpunkt, woerter, zeichen, zeichen_ohne, absaetze"
                " FROM zaehlungen WHERE besitzer = %s ORDER BY id DESC LIMIT %s",
                (_besitzer(kennung), ANZAHL),
            ).fetchall()
        return [
            {"id": nr, "dateiname": name, "zeitpunkt": zeit.isoformat(), **dict(zip(MASSE, zahlen))}
            for nr, name, zeit, *zahlen in zeilen
        ]

    def loesche(self, kennung, nr=None):
        """Löscht einen Eintrag oder alle, aber immer nur die eigenen."""
        with self._verbinde() as verbindung:
            verbindung.execute(
                "DELETE FROM zaehlungen WHERE besitzer = %s AND (%s::bigint IS NULL OR id = %s)",
                (_besitzer(kennung), nr, nr),
            )
