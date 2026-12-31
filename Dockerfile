FROM python:3.14.11-slim-trixie

# Eigener Benutzer ohne root-Rechte. Die feste Nummer braucht der Init-Container,
# damit er genau diesem Benutzer das Passwort lesbar macht.
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home app

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

# Zuerst die Bibliotheken: Ändert nur der Code, bleibt dieser Schritt im Cache.
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

COPY app/ app/

# Commit-Kennung für den Fuss der Seite, kommt beim Bauen mit --build-arg.
ARG APP_VERSION=lokal
ENV APP_VERSION=$APP_VERSION

USER 10001:10001
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", \
     "--worker-tmp-dir", "/dev/shm", "--no-control-socket", "app:create_app()"]
