# Verification evidence

Verified on 2026-11-15 (UTC+8): the implemented application passed Windows Docker/PostgreSQL, synchronized database concurrency, real browser workflows and restart persistence checks. This is not an official course grade or a public submission receipt.

## Evidence scope

### Independent audit revision

The latest functional revision is `83cead75b1841fb3133d77d7c28d77d9d71705f5`. Three independent reviewers found issues missed by the initial suite; fixes and before/after reproductions are documented in [INDEPENDENT_AUDIT.md](INDEPENDENT_AUDIT.md).

| Audit revision check | Actual result |
|---|---|
| macOS lightweight suite | 142 passed, 3 PostgreSQL-specific skips |
| Windows clean build/start/seed | New clone and fresh container from the audited source; all dependencies included; runtime network mode `none` |
| Full PostgreSQL suite | **145 passed in 15.91 s, zero skipped** |
| Audit reproductions | Old-source finalized regression file: 11 failures, 1 pass; old-source real lock-wait test: 1 failure. All corresponding fixed-source cases pass |
| Database-specific checks | Two original booking races plus actual job-row-lock waiting with a controlled clock; reset rollback on invalid date and simulated write failure |
| Repository checks | Django check, no migration drift, 25 requirement IDs and 53 named test references |

Audit logs and JUnit files are in the sibling `delivery-evidence/20261115-independent-audit` folder. The new delivery receipt identifies the exact final documentation/package commit, source hashes and post-packaging checks. The initial evidence below remains historical and is not substituted for this audit revision.

### Initial implementation evidence

Application revision: `917427cea3887aa86d69fbcea49d03bbac525656`, cloned from a Git bundle into a new clean Windows directory. Packaging documentation and the readiness helper were finalized afterward; the exact delivery commit and its post-packaging checks are recorded in the accompanying delivery receipt.

| Check | Actual result and scope |
|---|---|
| Lightweight suite | macOS / Python 3.12.7 / Django 5.2.19 / SQLite: 130 passed, 2 PostgreSQL skips |
| Complete image build | Windows Docker Desktop 29.8.1, Linux amd64 image; clean source clone, pinned Python base digest, all runtime/database/test dependencies built into one image |
| Delivered runtime | CPython 3.12.16, Django 5.2.19, PostgreSQL 15.20, non-root UID/GID 10001 |
| Migrations and seed | New empty volume initialized and migrated; seed reset produced 5 fictional users, 5 jobs, 6 applications, 3 future slots |
| Complete PostgreSQL suite | `python -m pytest -q --junitxml=/tmp/pairwise-pytest.xml`: **132 passed in 9.51 s, zero skipped** |
| Concurrent slot race | Two independent connections/clients synchronized by a barrier: exactly one 201, one 409 `Slot already booked`, one database booking |
| Concurrent application race | One application competing for two slots: exactly one 201, one 409, one database booking |
| Other checks | Django check, migration drift and 25-ID / 44-reference documentation structure checks; collectstatic during build |
| Real browser | Ego Browser over SSH tunnel to Windows; candidate login, skill normalization and private resume save, new Pending application, interview booking, employer view/status update, 403 employer resume request |
| Reservation retention | Employer changed Interviewing to Accepted; the same booking remained visible and the slot stayed reserved |
| Persistence | Normal stop/start preserved changed resume, 7 applications, 1 booking, 4 slots and Accepted status; browser reload retained employer session |
| Responsive UI | Desktop visual inspection; 390-pixel viewport rendered with document width 390 and no page horizontal overflow |
| Resource boundary | No Docker on the user's Mac; Windows container capped at 1 GiB / 2 CPUs; observed idle use 182.6 MiB at this checkpoint |

Raw build/start/test/restart logs and desktop/mobile PNGs are stored in the sibling `delivery-evidence/20261115` directory. A delivery receipt binds the final source commit, package hashes and final runtime checks. Earlier failed build attempts are retained separately and are not counted as passing results.

Tests exercise the actual business services and HTTP paths. SQL injection evidence observes ORM-bound parameters; XSS evidence renders user text; authenticated and anonymous CSRF/authentication outcomes are tested separately. The PostgreSQL tests use isolated `test_recruit`; they do not overwrite the application database. Browser validation used only fictional demo records.

The Windows SSH session initially could not call Docker Desktop's credential helper. A separate Docker configuration containing an explicitly anonymous public registry entry resolved the build; the user's existing login configuration was preserved. No application credential or new paid service was needed.

## Remaining external course steps

The public team repository is [fatmmouse/CSC4801_Team_Pairwise](https://github.com/fatmmouse/CSC4801_Team_Pairwise), assigned to Group 09 / Pairwise. Issues are enabled and all 10 official audit labels were imported on 2026-11-15. Publication of this documentation revision and its online CI result are verified separately in the private publication receipt.

Group registration and the exact-commit graded submission are distinct. At the 2026-11-15 check, Blackboard listed the project materials but no Final Project graded submission entry. The introduction slide gives November 26 (Week 11) as the initial submission deadline without an exact time. No formal submission, peer-audit result or member rehearsal is claimed.

No claim is made that optional AI exists, that an external hosted service is production-ready, or that these local results establish the final ranking. The implementation deliberately keeps the required deterministic score and uses no external AI service.
