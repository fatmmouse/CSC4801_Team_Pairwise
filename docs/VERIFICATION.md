# Verification evidence

## Verified on 2026-12-05 (UTC+8)

Verified code commit on `main`: `c964200ddac427bf0b5caa5c443dc2372f2a9b80` (merge of PR #61). Later commits on `main` change documentation only. These are the team's own checks, not an official course grade or a submission receipt.

### Week 12 peer-audit repairs

The repairs below were merged into `main` of [fatmmouse/CSC4801_Team_Pairwise](https://github.com/fatmmouse/CSC4801_Team_Pairwise) through PRs [#30](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/30) and [#48](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/48)–[#59](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/59). One row per repaired issue; root causes are summarized from the merged PR descriptions. Rows marked "Test gap" were FP-TEST-1 reports: the behaviour was already correct and the PR added the missing assertions.

| Issue | Root cause | PR | Regression test |
|---|---|---|---|
| [#24](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/24) | Django lowercased the email domain after the 254-character length check, so `İ` (U+0130) could grow a valid address to 255 characters and PostgreSQL returned a 500 | [#30](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/30) | `tests/test_peer_reviews_dec04.py` |
| [#25](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/25) | Sign-in and registration username/password inputs kept native `maxlength="150"`, which browsers count in UTF-16 units while the server counts code points | [#30](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/30) | `tests/test_peer_reviews_dec04.py` |
| [#26](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/26) | The #19 offset check covered API strings only; the HTML availability form used a parser that accepts offset minutes above 59 | [#30](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/30) | `tests/test_peer_reviews_dec04.py` |
| [#27](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/27) | The API accepted line breaks in single-line fields (job title, display name, company name), which the browser input then removed on any later edit; rows stored before the rejection still contained them | [#30](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/30), [#59](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/59) | `tests/test_peer_reviews_dec04.py`; `tests/test_issue27_stored_multiline.py` |
| [#28](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/28) | The API accepted passwords containing line breaks, which the single-line browser password input cannot submit | [#30](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/30) | `tests/test_peer_reviews_dec04.py` |
| [#29](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/29) | The dashboard job-card text column and section kept `min-width:auto`, so a long unbroken company name widened the grid and pushed match scores off-screen | [#30](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/30) | `tests/test_peer_reviews_dec04.py`; browser width check recorded in PR #30 |
| [#31](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/31) | Test gap: reversing both documented match tie-breakers left the suite green (production code unchanged) | [#56](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/56) | `tests/test_issue31_tiebreak_order.py` |
| [#32](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/32) | The container entrypoint started PostgreSQL without a port, so the server listened on 5432 while Django followed `DB_PORT` | [#57](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/57) | `tests/test_issue32_33_container_config.py` |
| [#33](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/33) | The socket directory was passed unquoted in the `pg_ctl -o` string, which `/bin/sh` split at spaces | [#57](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/57) | `tests/test_issue32_33_container_config.py` |
| [#34](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/34) | A Content-Type charset naming a non-text codec (`hex`, `base64_codec`) made Django raise `LookupError` while building the request | [#50](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/50) | `tests/test_issue34_charset.py` |
| [#35](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/35) | `GET /jobs/<id>/` read the job header and the ranked applicants in two queries, so a concurrent edit could mix job revisions on one page | [#54](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/54) | `tests/test_issue35_job_page_snapshot.py` |
| [#36](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/36) | Employer applicant rows showed only the display name and had no link to the application detail page | [#54](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/54) | `tests/test_issue36_applicant_identity.py` |
| [#37](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/37) | Test gap: removing every owner filter from the six list endpoints left the suite green (production code unchanged) | [#56](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/56) | `tests/test_issue37_owner_filters.py` |
| [#38](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/38) | Django's `EmailField` added a native `maxlength=320` to the register email input | [#48](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/48) | `tests/test_issue38_email_maxlength.py` (added in [#61](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/61)) |
| [#39](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/39) | Test gap: replacing server-side logout with cookie deletion left the suite green (production code unchanged) | [#56](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/56) | `tests/test_issue39_server_logout.py` |
| [#40](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/40) | A quoted session cookie containing an octal NUL decoded to a session key PostgreSQL cannot bind, so every route returned 500 before authentication; PR #58 makes the test send the raw header | [#49](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/49), [#58](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/58) | `tests/test_issue40_session_nul.py` |
| [#41](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/41) | Job-title and display-name tie-break keys used `lower()`, so caseless-equal names such as `Straße` / `STRASSE` did not fall through to the ID tie-break; PR #52 updates SPEC.md | [#51](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/51), [#52](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/52) | `tests/test_issue41_casefold.py` |
| [#42](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/42) | Test gap: no test asserted the match score rendered on each dashboard card (production code unchanged) | [#55](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/55) | `tests/test_issue42_dashboard_score.py` |
| [#43](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/43) | Test gap: no test asserted that the employer's status select preselects the current status (production code unchanged) | [#55](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/55) | `tests/test_issue43_applicant_status.py` |
| [#44](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/44) | Test gap: no test asserted the employer name on the candidate's applications list (production code unchanged) | [#55](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/55) | `tests/test_issue44_employer_label.py` |
| [#45](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/45) | Test gap: no test asserted that a browser company-description edit is saved (production code unchanged) | [#53](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/53) | `tests/test_issue45_company_description.py` |
| [#46](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/46) | Test gap: no test asserted that a browser skills edit is saved and reaches matching (production code unchanged) | [#53](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/53) | `tests/test_issue46_candidate_skills_edit.py` |
| [#47](https://github.com/fatmmouse/CSC4801_Team_Pairwise/issues/47) | Test gap: no test asserted that the browser slot-delete form removes that slot (production code unchanged) | [#53](https://github.com/fatmmouse/CSC4801_Team_Pairwise/pull/53) | `tests/test_issue47_slot_delete.py` |

### GitHub Actions on `main`

| Check | Actual result |
|---|---|
| Workflow | "Verify local grading environment", [run 47394053678](https://github.com/fatmmouse/CSC4801_Team_Pairwise/actions/runs/47394053678) |
| Commit | `c964200ddac427bf0b5caa5c443dc2372f2a9b80` (merge of PR #61) |
| Environment | Image built from the repository `Dockerfile`; PostgreSQL inside the container; `seed_demo --reset` |
| Complete suite | `python -m pytest -q`: **259 passed** |
| Migration check | `makemigrations --check --dry-run`: No changes detected |

### Fresh Windows container build

- Windows 11 Pro 10.0.26200, Docker 29.8.1: clean clone, image build, migrate, seed, full suite: no-cache build of `c964200` from a fresh clone, `/health/` reported PostgreSQL, **259 passed**, zero skipped; `makemigrations --check` reported no changes; container and volume removed afterwards

## Historical: verified on 2026-11-15 (UTC+8)

This section is the record of the 2026-11-15 checkpoint and is superseded by the 2026-12-05 section above. Commits, test counts and course status below describe that date only.

On 2026-11-15 (UTC+8) the implemented application passed Windows Docker/PostgreSQL, synchronized database concurrency, real browser workflows and restart persistence checks. This is not an official course grade or a public submission receipt.

### Evidence scope

#### Independent audit revision

The functional revision audited at that checkpoint was `83cead75b1841fb3133d77d7c28d77d9d71705f5`. Three independent reviewers found issues missed by the initial suite; fixes and before/after reproductions are documented in [INDEPENDENT_AUDIT.md](INDEPENDENT_AUDIT.md).

| Audit revision check | Actual result |
|---|---|
| macOS lightweight suite | 142 passed, 3 PostgreSQL-specific skips |
| Windows clean build/start/seed | New clone and fresh container from the audited source; all dependencies included; runtime network mode `none` |
| Full PostgreSQL suite | **145 passed in 15.91 s, zero skipped** |
| Audit reproductions | Old-source finalized regression file: 11 failures, 1 pass; old-source real lock-wait test: 1 failure. All corresponding fixed-source cases pass |
| Database-specific checks | Two original booking races plus actual job-row-lock waiting with a controlled clock; reset rollback on invalid date and simulated write failure |
| Repository checks | Django check, no migration drift, 25 requirement IDs and 53 named test references |

Audit logs and JUnit files are in the sibling `delivery-evidence/20261115-independent-audit` folder. The new delivery receipt identifies the exact final documentation/package commit, source hashes and post-packaging checks. The initial evidence below remains historical and is not substituted for this audit revision.

#### Initial implementation evidence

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

### Remaining external course steps (as of 2026-11-15)

The public team repository is [fatmmouse/CSC4801_Team_Pairwise](https://github.com/fatmmouse/CSC4801_Team_Pairwise), assigned to Group 09 / Pairwise. Issues are enabled and all 10 official audit labels were imported on 2026-11-15. Publication of this documentation revision and its online CI result are verified separately in the private publication receipt.

Group registration and the exact-commit graded submission are distinct. At the 2026-11-15 check, Blackboard listed the project materials but no Final Project graded submission entry. The introduction slide gives November 26 (Week 11) as the initial submission deadline without an exact time. No formal submission, peer-audit result or member rehearsal is claimed.

No claim is made that optional AI exists, that an external hosted service is production-ready, or that these local results establish the final ranking. The implementation deliberately keeps the required deterministic score and uses no external AI service.
