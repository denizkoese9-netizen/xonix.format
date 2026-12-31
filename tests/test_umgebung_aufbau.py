"""Mit echten Containern: Absicherung und Init-Container."""

import json

import pytest

from umgebung import Umgebung, docker

pytestmark = pytest.mark.docker


def test_app_laeuft_nicht_als_root_und_kann_nichts_schreiben(container):
    assert container.compose("exec", "-T", "app", "id", "-u").stdout.strip() == "10001"
    versuch = container.compose("exec", "-T", "app", "sh", "-c", "touch /srv/x || touch /tmp/x", pruefen=False)
    assert versuch.returncode != 0
    assert "Read-only file system" in versuch.stderr


def test_nur_die_app_hat_einen_port_und_nur_am_laptop(container):
    ports = {d: container.details(d)["HostConfig"]["PortBindings"] for d in ("init", "db", "app")}
    assert not ports["init"] and not ports["db"]
    assert ports["app"] == {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(container.port)}]}


def test_datenbank_haengt_nur_am_internen_netz(container):
    netze = {d: set(container.details(d)["NetworkSettings"]["Networks"]) for d in ("db", "app")}
    intern, aussen = f"{container.name}_intern", f"{container.name}_aussen"
    assert netze == {"db": {intern}, "app": {intern, aussen}}
    assert json.loads(docker("network", "inspect", intern).stdout)[0]["Internal"] is True


def test_daten_liegen_im_benannten_volume(container):
    """Ein falscher Pfad gäbe ein namenloses Volume, das beim Neuerstellen verloren ginge."""
    volumes = {d: {m["Destination"]: m["Name"] for m in container.details(d)["Mounts"]} for d in ("init", "db", "app")}
    daten, geheimnis = f"{container.name}_daten", f"{container.name}_geheimnis"
    assert volumes == {
        "init": {"/var/lib/postgresql": daten, "/geheimnis": geheimnis},
        "db": {"/var/lib/postgresql": daten, "/run/geheimnis": geheimnis},
        "app": {"/run/geheimnis": geheimnis},
    }
    assert container.sql("SHOW data_directory").startswith("/var/lib/postgresql/")


def test_init_bricht_ab_wenn_nur_das_passwort_fehlt(leere_umgebung):
    u: Umgebung = leere_umgebung
    u.compose("up", "-d", "--wait", "db")
    u.compose("down")
    u.loesche_volume("geheimnis")
    lauf = u.compose("up", "-d", "db", pruefen=False)
    assert lauf.returncode != 0
    assert "ABBRUCH" in u.compose("logs", "init").stdout
    inhalt = u.compose("run", "--rm", "--entrypoint", "ls", "init", "-A", "/geheimnis").stdout
    assert inhalt.strip() == ""  # kein neues Passwort
