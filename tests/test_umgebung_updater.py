"""Mit echten Containern: Der Updater ersetzt nur die App, und der Rückweg funktioniert.

Statt ghcr.io dient eine eigene Registry auf diesem Rechner, siehe UmgebungMitUpdater.
"""

import time

import pytest

from docx_baukasten import docx, p
from umgebung import COMPOSE, Browser, UmgebungMitUpdater, docker

pytestmark = pytest.mark.docker


@pytest.fixture
def u(test_image):
    umgebung = UmgebungMitUpdater()
    try:
        umgebung.starte_registry()
        umgebung.veroeffentliche("eins")
        umgebung.compose("up", "-d", "--wait", "--wait-timeout", "120")
        yield umgebung
    finally:
        umgebung.raeume_auf()


def warte(bedingung, sekunden=120):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if bedingung():
            return True
        time.sleep(0.5)
    return False


def zeigt(umgebung, version):
    """Die Version steht im Fuss der Seite, und die App ist gesund."""
    def bedingung():
        try:
            return f"Version {version}<" in Browser(umgebung).anfrage("GET", "/")[1]
        except OSError:  # während des Wechsels kurz nicht erreichbar
            return False
    if not warte(bedingung):
        raise AssertionError(f"Version {version} erscheint nicht\n{umgebung.log()}")
    umgebung.warte_auf("healthy")


def stand(umgebung, *dienste):
    return {d: (umgebung.details(d)["Id"], umgebung.details(d)["State"]["StartedAt"]) for d in dienste}


def fehler(umgebung):
    return umgebung.log().count("FEHLER")


def test_neue_version_und_rueckweg(u):
    ich = Browser(u)
    ich.zaehle(docx(p("eins zwei drei")), "bleibt.docx")
    verlauf, andere = ich.verlauf(), stand(u, "db", "tunnel", "init", "updater")
    zeigt(u, "eins")

    # Ohne neue Version bleibt der Container derselbe, auch nach vielen Durchläufen.
    app = stand(u, "app")
    time.sleep(10)
    assert stand(u, "app") == app
    assert "ersetzt" not in u.log()

    u.veroeffentliche("zwei")
    zeigt(u, "zwei")
    assert u.log().count("App ersetzt: eins -> zwei") == 1

    # Rückweg, Stufe 1: nur die Zeile in .env. Auch eine neuere Version kommt danach nicht.
    u.setze_tag("eins")
    zeigt(u, "eins")
    u.veroeffentliche("drei")
    time.sleep(10)
    zeigt(u, "eins")
    # Stufe 2: wieder «main».
    u.setze_tag("main")
    zeigt(u, "drei")
    assert "App ersetzt: eins -> drei" in u.log()

    assert stand(u, "db", "tunnel", "init", "updater") == andere
    # Der Tunnel lief durch und findet trotzdem die neue App.
    assert "Version drei<" in u.compose("exec", "-T", "tunnel", "wget", "-qO-", "http://app:8000/").stdout
    assert ich.verlauf() == verlauf
    assert fehler(u) == 0

    # Compose auf dem Rechner und Compose im Updater können verschiedene Versionen sein. Sie
    # dürfen die App nicht abwechselnd ersetzen.
    u.compose("up", "-d")
    app, ersetzt = stand(u, "app"), u.log().count("ersetzt")
    time.sleep(10)
    assert stand(u, "app") == app
    assert u.log().count("ersetzt") == ersetzt
    assert stand(u, "db", "tunnel", "updater") == {d: andere[d] for d in ("db", "tunnel", "updater")}


def test_ohne_internet_laeuft_die_app_weiter(u):
    u.veroeffentliche("zwei")
    zeigt(u, "zwei")
    app = stand(u, "app")
    docker("stop", u.registry)
    # Docker Desktop wartet bei einer stummen Registry 30 Sekunden, darum genügt ein Fehler.
    assert warte(lambda: "FEHLER beim Holen des Images" in u.log())
    assert stand(u, "app") == app
    # Der Rückweg klappt trotzdem, weil das alte Image noch auf dem Rechner liegt.
    u.setze_tag("eins")
    zeigt(u, "eins")
    # Danach geht es von selbst weiter.
    u.setze_tag("main")
    docker("start", u.registry)
    u.veroeffentliche("drei")
    zeigt(u, "drei")


def test_falsche_einstellung_laesst_die_app_laufen(u):
    app = stand(u, "app")
    u.setze_tag("gibtsnicht")
    assert warte(lambda: fehler(u) >= 2)
    assert "FEHLER beim Holen des Images" in u.log() and "gibtsnicht" in u.log()

    u.setze_tag("eins")
    u.veroeffentliche("zwei")
    u._env_datei.unlink()  # ohne .env gälte «main», also «zwei»
    # Ohne .env kennt auch der Test das Profil nicht mehr, darum steht es hier im Befehl.
    log = lambda: docker("logs", f"{u.name}-updater-1").stdout
    assert warte(lambda: log().count("env file") >= 2)
    u.setze_tag("eins")
    assert stand(u, "app") == app, u.log()


def test_updater_ist_abgeschottet(u):
    details = u.details("updater")
    assert {(m["Destination"], m["RW"]) for m in details["Mounts"]} == {("/var/run/docker.sock", True), ("/betrieb", False)}
    assert set(details["NetworkSettings"]["Networks"]) == {"none"}
    assert not details["HostConfig"]["PortBindings"]
    inhalt = u.compose("exec", "-T", "updater", "ls", "-A", "/betrieb").stdout.split()
    assert sorted(inhalt) == [".env", "compose.yaml"]
    versuch = u.compose("exec", "-T", "updater", "touch", "/betrieb/x", pruefen=False)
    assert versuch.returncode and "Read-only file system" in versuch.stderr
    assert details["Config"]["Image"].partition(":")[2] not in ("", "latest")


@pytest.mark.parametrize("profile, erwartet", [
    ("", []), ("tunnel", ["tunnel"]), ("updater", ["updater"]), ("tunnel,updater", ["tunnel", "updater"])])
def test_tunnel_und_updater_einzeln_waehlbar(tmp_path, profile, erwartet):
    env = tmp_path / ".env"
    env.write_text(f"COMPOSE_PROFILES={profile}\n", "utf-8")
    dienste = docker("compose", "-f", str(COMPOSE), "--env-file", str(env), "config", "--services").stdout.split()
    assert sorted(set(dienste) - {"app", "db", "init"}) == erwartet


def test_updater_einzeln_ausschalten(u):
    andere = stand(u, "app", "db", "tunnel")
    u.compose("rm", "-sf", "updater")
    u.veroeffentliche("zwei")
    time.sleep(10)
    assert "updater" not in u.compose("ps", "-a", "--services").stdout.split()
    assert stand(u, "app", "db", "tunnel") == andere
    # Und wieder ein.
    u.compose("up", "-d", "--no-deps", "updater")
    zeigt(u, "zwei")
