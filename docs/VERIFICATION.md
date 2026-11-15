# Verification evidence

Status at the implementation checkpoint (2026-11-15, UTC+8): local lightweight checks passed; Windows Docker/PostgreSQL and browser acceptance are in progress. This is not an official course grade or a public submission receipt.

## Evidence scope

- macOS, Python 3.12.7, Django 5.2.19, SQLite: `python -m pytest -q` — 130 passed, 2 skipped. Only the two PostgreSQL race tests are skipped. This includes strict unauthenticated-write versus CSRF ordering.
- `python manage.py check`, `python manage.py makemigrations --check --dry-run`, and `python manage.py collectstatic --noinput` passed.
- Source review and real test inputs cover authentication, ownership, private resumes, matching, application constraints, scheduling, SQL binding, HTML escaping, CSRF and malformed Unicode rejection.
- The required PostgreSQL concurrency, complete Docker clean-build/start/seed/test flow, persistence after restart and real browser paths still require recorded runtime evidence. The presence of source/tests alone does not satisfy these gates.

## Remaining external course steps

No team remote, public commit URL, live imported audit labels, formal submission, peer-audit result or member rehearsal is claimed. These depend on the actual team, published deadlines and authorized destination.
