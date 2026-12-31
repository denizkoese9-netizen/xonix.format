import pytest

import umgebung


@pytest.fixture(scope="session")
def test_image():
    umgebung.baue_image()


@pytest.fixture(scope="module")
def container(test_image):
    """Laufende Umgebung mit eigenem Namen, wird am Schluss samt Volumes entfernt."""
    u = umgebung.Umgebung()
    try:
        u.starte()
        yield u
    finally:
        u.raeume_auf()


@pytest.fixture
def leere_umgebung(test_image):
    """Noch nichts gestartet."""
    u = umgebung.Umgebung()
    try:
        yield u
    finally:
        u.raeume_auf()
