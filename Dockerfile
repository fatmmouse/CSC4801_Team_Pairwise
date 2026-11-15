FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DB_ENGINE=postgres DB_NAME=recruit DB_USER=pairwise \
    DB_HOST=/data/socket DB_PORT=5432 \
    PGDATA=/data/postgres DJANGO_SECRET_FILE=/data/django-secret \
    PATH=/usr/lib/postgresql/15/bin:$PATH
WORKDIR /app

# One image includes the database and all runtime/test dependencies.
RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-15 tini \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 pairwise \
    && mkdir -p /data /app/staticfiles \
    && chown -R pairwise:pairwise /data /app
COPY requirements.lock requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY --chown=pairwise:pairwise . .
USER pairwise
RUN DJANGO_SECRET_KEY=build-placeholder-only python manage.py collectstatic --noinput
VOLUME ["/data"]
EXPOSE 8080
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/', timeout=2)"
ENTRYPOINT ["/usr/bin/tini", "--", "python", "scripts/container_entrypoint.py"]
