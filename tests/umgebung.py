"""Eigene Umgebung aus echten Containern für Tests.

Sie läuft immer unter einem zufälligen Namen «xonix-test-…». Die echte Umgebung
«xonix-format» und ihre Volumes werden nie angefasst.
"""

import json
import os
import pathlib
import secrets
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

WURZEL = pathlib.Path(__file__).parent.parent
PRAEFIX = "xonix-test-"
COMPOSE = WURZEL / "betrieb" / "compose.yaml"
# Immer dabei: ersetzt cloudflared, damit ein Test nie einen echten Tunnel öffnet.
TUNNEL_ERSATZ = WURZEL / "tests" / "tunnel-ersatz.yaml"
IMAGE = "ghcr.io/denizkoese9-netizen/xonix.format:test"
REGISTRY = "registry:3.1.1"  # nur für Tests, ersetzt ghcr.io


def docker(*befehl, env=None, pruefen=True):
    lauf = subprocess.run(["docker", *befehl], capture_output=True, encoding="utf-8", errors="replace",
                          env=env, timeout=300)
    if pruefen and lauf.returncode:
        raise AssertionError(f"docker {' '.join(befehl)}\n{lauf.stdout}\n{lauf.stderr}")
    return lauf


def baue_image():
    docker("build", "-q", "-t", IMAGE, "--build-arg", "APP_VERSION=test", str(WURZEL))


def freier_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Umgebung:
    def __init__(self):
        self.name = PRAEFIX + secrets.token_hex(4)
        self.port = freier_port()
        # Leere Datei statt betrieb/.env, damit eigene Einstellungen den Test nicht verändern.
        self._ordner = tempfile.TemporaryDirectory()
        self._env_datei = pathlib.Path(self._ordner.name, "leer.env")
        self._env_datei.touch()
        self._env = {k: v for k, v in os.environ.items() if not k.startswith(("COMPOSE_", "APP_"))}
        self._env |= {"APP_TAG": "test", "APP_PORT": str(self.port)}
        self._compose_datei = COMPOSE

    def compose(self, *befehl, pruefen=True):
        assert self.name.startswith(PRAEFIX)
        return docker("compose", "-p", self.name, "-f", str(self._compose_datei), "-f", str(TUNNEL_ERSATZ),
                      "--env-file", str(self._env_datei), *befehl, env=self._env, pruefen=pruefen)

    def starte(self):
        self.compose("up", "-d", "--wait", "--wait-timeout", "120", "db", "app")

    def raeume_auf(self):
        self.compose("--profile", "*", "down", "-v", "--timeout", "5", pruefen=False)
        self._ordner.cleanup()

    def loesche_volume(self, kurz):
        assert self.name.startswith(PRAEFIX)
        docker("volume", "rm", f"{self.name}_{kurz}")

    def details(self, dienst):
        nummer = self.compose("ps", "-aq", dienst).stdout.split()[0]
        return json.loads(docker("inspect", nummer).stdout)[0]

    def zustand(self, dienst="app"):
        return self.details(dienst)["State"]["Health"]["Status"]

    def warte_auf(self, zustand, dienst="app", sekunden=90):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            if self.zustand(dienst) == zustand:
                return
            time.sleep(1)
        raise AssertionError(f"{dienst} ist nach {sekunden} s nicht {zustand}")

    def sql(self, befehl):
        return self.compose("exec", "-T", "db", "psql", "-U", "wortzaehler", "-d", "wortzaehler",
                            "-Atc", befehl).stdout.strip()

    def passwort(self):
        return self.compose("exec", "-T", "db", "cat", "/run/geheimnis/db-passwort").stdout.strip()


class UmgebungMitUpdater(Umgebung):
    """Eigene Kopie von betrieb/ und eigene Registry statt ghcr.io.

    Der Updater hat vollen Zugriff auf Docker und liest den Projektnamen aus compose.yaml.
    Darum trägt die Kopie den Testnamen. Er kann die echte Umgebung so nie treffen.
    """

    def __init__(self):
        super().__init__()
        self.registry = f"{self.name}-registry"
        self._registry_port = freier_port()
        self.image = f"localhost:{self._registry_port}/xonix.format"
        self.tags = set()
        # Auf Linux muss der Updater den Ordner lesen dürfen, wie einen normalen Projektordner.
        pathlib.Path(self._ordner.name).chmod(0o755)

        text = COMPOSE.read_text("utf-8")
        for alt, neu in (("name: xonix-format\n", f"name: {self.name}\n"),
                         ("ghcr.io/denizkoese9-netizen/xonix.format:", f"{self.image}:"),
                         ("sleep 60 ", "sleep 2 ")):  # damit der Test nicht Minuten wartet
            assert text.count(alt) == 1, alt
            text = text.replace(alt, neu)
        assert "xonix-format" not in text
        self._compose_datei = pathlib.Path(self._ordner.name, "compose.yaml")
        self._compose_datei.write_text(text, "utf-8", newline="\n")
        self._env_datei.unlink()
        self._env_datei = pathlib.Path(self._ordner.name, ".env")
        # Version und Port kommen hier nur aus .env, wie auf dem Laptop.
        del self._env["APP_TAG"], self._env["APP_PORT"]
        self.setze_tag("main")

    def setze_tag(self, tag):
        self._env_datei.write_text(f"COMPOSE_PROFILES=tunnel,updater\nAPP_TAG={tag}\nAPP_PORT={self.port}\n", "utf-8")

    def starte_registry(self):
        docker("run", "-d", "--name", self.registry, "-p", f"127.0.0.1:{self._registry_port}:5000", REGISTRY)

    def veroeffentliche(self, version):
        """Wie die Pipeline: Image mit der Version ablegen, dann zeigt «main» darauf.

        «main» entsteht nur in der Registry. Lokal könnte der Updater das Tag zwischen Bauen
        und Hochladen auf die alte Version zurücksetzen, weil beide dasselbe Docker benutzen.
        """
        self.tags |= {version, "main"}
        name = f"{self.image}:{version}"
        docker("build", "-q", "-t", name, "--build-arg", f"APP_VERSION={version}", str(WURZEL))
        docker("push", "-q", name)
        docker("buildx", "imagetools", "create", "--tag", f"{self.image}:main", name)

    def log(self):
        return self.compose("logs", "--no-log-prefix", "updater").stdout

    def raeume_auf(self):
        super().raeume_auf()
        docker("rm", "-fv", self.registry, pruefen=False)
        docker("rmi", *(f"{self.image}:{t}" for t in self.tags), pruefen=False)


class Browser:
    """Schickt Anfragen an die Umgebung und merkt sich das Cookie."""

    def __init__(self, umgebung):
        self.umgebung = umgebung
        self.cookie = None

    def anfrage(self, methode, pfad, daten=None, kopf=()):
        anfrage = urllib.request.Request(f"http://127.0.0.1:{self.umgebung.port}{pfad}", daten, dict(kopf), method=methode)
        if self.cookie:
            anfrage.add_header("Cookie", self.cookie)
        try:
            antwort = urllib.request.urlopen(anfrage, timeout=30)
        except urllib.error.HTTPError as fehler:
            antwort = fehler
        with antwort:
            inhalt = antwort.read().decode()
            if gesetzt := antwort.headers.get("Set-Cookie"):
                self.cookie = gesetzt.split(";")[0]
            istjson = antwort.headers.get_content_type() == "application/json"
        return antwort.status, json.loads(inhalt) if istjson else inhalt

    def zaehle(self, daten, name="probe.docx"):
        grenze = secrets.token_hex(16)
        kopf = f'--{grenze}\r\nContent-Disposition: form-data; name="datei"; filename="{name}"\r\n\r\n'
        inhalt = kopf.encode() + daten + f"\r\n--{grenze}--\r\n".encode()
        return self.anfrage("POST", "/api/zaehlen", inhalt,
                            {"Content-Type": f"multipart/form-data; boundary={grenze}"})

    def verlauf(self):
        status, daten = self.anfrage("GET", "/api/verlauf")
        assert status == 200, daten
        return daten["eintraege"]
