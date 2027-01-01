"""Mit echten Containern: Der Tunnel startet nur auf Wunsch und erreicht nur die App.

Statt cloudflared läuft ein Ersatz mit denselben Netzen, siehe tunnel-ersatz.yaml.
"""

import pytest

from umgebung import COMPOSE, WURZEL, docker

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module")
def mit_tunnel(container):
    container.compose("--profile", "tunnel", "up", "-d", "--wait", "tunnel")
    return container


def im(umgebung, dienst, *befehl):
    return umgebung.compose("exec", "-T", dienst, *befehl, pruefen=False)


def test_ohne_env_startet_weder_tunnel_noch_updater(container):
    container.compose("up", "-d")  # alles, was ohne Einstellungen startet
    assert container.compose("ps", "-a", "--services").stdout.split() == ["app", "db", "init"]


def test_vorlage_schaltet_tunnel_und_updater_ein(container):
    vorlage = WURZEL / "betrieb" / ".env.example"
    dienste = docker("compose", "-f", str(COMPOSE), "--env-file", str(vorlage), "config", "--services",
                     env=container._env).stdout.split()
    assert sorted(dienste) == ["app", "db", "init", "tunnel", "updater"]
    assert "passwor" not in "".join(z for z in vorlage.read_text("utf-8").lower().splitlines() if z[:1] != "#")


def test_tunnel_hat_eine_feste_version(container):
    images = docker("compose", "-f", str(COMPOSE), "--profile", "tunnel", "config", "--images",
                    env=container._env).stdout.split()
    version = next(i for i in images if "cloudflared" in i).partition(":")[2]
    assert version and version != "latest"


def test_tunnel_haengt_nur_am_aeusseren_netz(mit_tunnel):
    details = mit_tunnel.details("tunnel")
    assert set(details["NetworkSettings"]["Networks"]) == {f"{mit_tunnel.name}_aussen"}
    assert not details["HostConfig"]["PortBindings"]
    assert not [m for m in details["Mounts"] if m["Name"].startswith(mit_tunnel.name)]  # kein Weg zum Passwort


def test_tunnel_erreicht_die_app_aber_nie_die_datenbank(mit_tunnel):
    antwort = im(mit_tunnel, "tunnel", "wget", "-qO-", "-T", "5", "http://app:8000/health")
    assert '"status":"ok"' in antwort.stdout

    adresse = mit_tunnel.details("db")["NetworkSettings"]["Networks"][f"{mit_tunnel.name}_intern"]["IPAddress"]
    # Gegenprobe: Von der App aus antwortet genau diese Adresse. Der Test misst also das Richtige.
    probe = "import socket, sys; socket.create_connection((sys.argv[1], 5432), 5)"
    for ziel in ("db", adresse):
        assert im(mit_tunnel, "app", "python", "-c", probe, ziel).returncode == 0
        assert im(mit_tunnel, "tunnel", "pg_isready", "-t", "5", "-h", ziel).returncode == 2  # keine Antwort
