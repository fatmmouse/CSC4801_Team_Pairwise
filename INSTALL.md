# Installation and local grading

Pairwise runs completely inside one image: Python 3.12, Django 5.2.19, PostgreSQL 15, Gunicorn, static assets, migrations and test dependencies. No LLM, external database, paid credential or runtime image download is required. PostgreSQL listens only on an internal Unix socket. The container runs as UID 10001 (`pairwise`).

## Prerequisites

- Docker Engine/Desktop with Linux containers and a working Docker daemon; verified with Docker Engine 29.8.1 on Windows Docker Desktop. Allow approximately 2 GB free memory and space for the image and build cache.
- Git for cloning/checking out the exact commit; verified with Git 2.55.0.windows.3. These are verified versions, not claimed minimum versions. Windows Docker Desktop requires its supported WSL2 backend.
- Network access for the initial image build (Docker Hub, Debian packages, PyPI). Normal start, seed and tests use installed dependencies only.

The Docker base is `python:3.12-slim-bookworm`; PostgreSQL 15 and tini are installed into that image from Debian during build. There is no second dependency image. All Python runtime and test versions are pinned in `requirements.lock`.

## Build and start — PowerShell, macOS or Linux

Run at the repository root after checking out the intended commit:

```sh
docker build -t pairwise:local .
docker volume create pairwise-data
docker run --pull=never -d --name pairwise --memory=1g --cpus=2 -p 127.0.0.1:8080:8080 -v pairwise-data:/data pairwise:local
docker exec pairwise python scripts/wait_ready.py
docker logs pairwise
```

The wait command polls for up to 60 seconds and exits nonzero if the complete runtime fails to start. `http://127.0.0.1:8080/health/` returns `{"status":"ok","database":"postgresql"}` when ready. Initial startup creates the database and applies migrations automatically. Startup does not seed or reset data. `--pull=never` ensures runtime never pulls an image.

```sh
docker exec pairwise python manage.py migrate --noinput
docker exec pairwise python manage.py seed_demo --reset
docker exec pairwise python -m pytest -q
docker exec pairwise python manage.py makemigrations --check --dry-run
```

`seed_demo --reset` erases data in the configured application database; use it for this expendable local/demo installation. To preserve existing work, do not reseed. Seeding a nonempty database without `--reset` fails rather than silently overwriting it.

The complete test command is non-interactive and exits nonzero on failure. Tests use isolated `test_recruit`, separate from the running application's `recruit` database. Three PostgreSQL-specific tests cover two synchronized booking races and one real row-lock wait with a controlled clock and independent database connections; they do not perform load testing. The complete command must have no PostgreSQL skips in Docker.

Open `http://127.0.0.1:8080/`. Demo accounts: `alice`, `bob`, `robin` (Candidate); `north`, `south` (Employer). All use the local/demo-only password `Pairwise-demo-2026!`. These are fictional examples.

## Migrations, deterministic seed and timezone

Committed migrations are under `recruit/migrations/`. One `seed_demo --reset` resets and seeds all required scenarios. The default slot date is seven days after the local date, at 09:00 Asia/Shanghai; IDs, relationships and content reset consistently. For exact future timestamps:

```sh
docker exec pairwise python manage.py seed_demo --reset --base-date 2030-03-01
```

Choose a date still in the future when executing. All UI times use Asia/Shanghai (UTC+08:00); database timestamps are timezone-aware. JSON slot creation requires an explicit timezone offset, e.g. `2030-03-01T09:00:00+08:00`. Browser datetime inputs use the documented UI timezone.

The anchor must also leave room for the next day's demonstration slot. Invalid or overflowing dates fail before reset. Reset and all new seed records use one database transaction, so a failed seed preserves the previous data.

## Data persistence and restart

`/data` contains PostgreSQL state, the private generated signing key and database log. The named volume survives container replacement; images do not include it.

```sh
docker stop --time 30 pairwise
docker start pairwise
```

After rebuilding, stop the old container and replace it using the same named volume. Do not remove a volume unless its data is disposable or backed up. PostgreSQL major-version changes need a separate upgrade; this image stays on major version 15.

## Environment variables

`.env.example` lists placeholders; it is not loaded automatically. Pass overrides with Docker `-e` or your shell. No override is needed for local grading.

| Variable | Default / purpose |
|---|---|
| `DB_ENGINE` | `postgres` in Docker; omitted selects SQLite for lightweight development |
| `DB_NAME`, `DB_USER` | `recruit`, `pairwise` in Docker |
| `DB_HOST`, `DB_PORT` | `/data/socket`, `5432` in Docker; the bundled server and Django both use these values (the port names the Unix socket file `.s.PGSQL.<port>`; paths may contain spaces); database is not exposed over TCP |
| `PGDATA` | `/data/postgres`; initialized by the entrypoint |
| `DJANGO_SECRET_FILE` | `/data/django-secret` in Docker; generated privately and persisted |
| `DJANGO_SECRET_KEY` | Optional explicit signing key; never commit a real key |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1],testserver`; explicitly override for other hostnames |
| `DJANGO_DEBUG` | `0`; local runtime never needs debug mode |
| `SQLITE_PATH` | `data.sqlite3` at repository root; optional development only |

The self-contained entrypoint expects its built-in `pairwise` database role and Unix socket. External PostgreSQL configuration is optional development via `manage.py`.

## Browser smoke test

1. Sign in as `north`. Open Data Engineer, check sorted applicants and four status options. Open interview slots.
2. Sign out and sign in as `alice`. Open the private profile, edit and save. Observe the dashboard's match scores and title-based tie order.
3. Open Alice's Data Engineer application (`Interviewing`) and book a slot. Confirm its time.
4. Sign in as `north`; confirm the same booking in the applicant row and application detail. Change status to Accepted; confirm reservation remains.
5. With the employer session, request `/profile/3/` (Alice after reset): 403. Changing IDs must never reveal raw resumes.
6. Reset seed before another demonstration. See `docs/DEMO.md` for walkthrough and code discussion.

## Optional lightweight development (not PostgreSQL acceptance)

Use CPython 3.12 or 3.13 and an isolated environment. POSIX shells:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py seed_demo --reset
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python -m pytest -q
.venv/bin/python manage.py runserver --noreload 127.0.0.1:8080
```

Windows PowerShell uses `py -3.12 -m venv .venv` and `.venv\Scripts\python.exe` instead of `.venv/bin/python`. SQLite explicitly skips three PostgreSQL-specific tests; it is not row-locking evidence. On the user's Mac, Docker must remain off; all container acceptance runs on the authorized Windows laptop.

## Troubleshooting

- Docker pipe/socket missing: start Docker Desktop and wait for its Linux engine. Do not switch to Windows containers.
- Build cannot reach registry/package index: diagnose that network path. No application secret is involved; build must finish before offline runtime.
- Host port 8080 occupied: publish `-p 127.0.0.1:18080:8080`; container port stays 8080.
- Permission denied on `/data`: use a named volume, which receives image UID 10001 ownership. Bind mounts must be writable by that UID.
- Database startup failure: inspect `docker logs pairwise` and `/data/postgres.log`. Never point this environment at someone else's data directory.
- Missing CSS outside Docker: run `collectstatic --noinput`; Docker does it during build.
- Reset rejects past date: use a future base date or moving default.
- POST returns 403: use a same-origin session/form. JSON clients GET `/api/csrf/`, send `X-CSRFToken` and update it after login; do not disable CSRF.
- Windows SSH reports a missing logon session while pulling public images: the desktop credential helper may be inaccessible in that SSH session. Use a separate `DOCKER_CONFIG` directory with `config.json` containing `{"auths":{"https://index.docker.io/v1/":{}}}` for anonymous public Docker Hub access. Set that variable to an absolute Windows path and pass the existing engine endpoint (`--host npipe:////./pipe/dockerDesktopLinuxEngine`) if needed. Do not erase or change the user's normal Docker login configuration. This is a host-session issue, not an application credential requirement.
