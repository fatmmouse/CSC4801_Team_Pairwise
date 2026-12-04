# Pairwise implementation specification

Pairwise is a local recruiting platform with exactly two application roles: Candidate and Employer. The course baseline is deterministic skill overlap. Optional AI, external email, PDF extraction and cloud hosting are not implemented. No third-party account or paid key is required.

This describes implemented behavior, not verification results. The requirement–implementation–test mapping is in README.md; execution evidence is recorded separately.

## Architecture

Server-rendered Django templates provide the browser UI. HTML views and the JSON API both invoke `recruit/services.py` for role, ownership, validation and transaction rules. `recruit/matching.py` is the only score implementation. Django ORM supplies bound database parameters. Django authentication supplies salted password hashes and database-backed sessions.

The delivered Docker environment contains the app and PostgreSQL in one image. SQLite is for lightweight development. SQLite tests alone cannot prove PostgreSQL row-lock behavior. See INSTALL.md for actual build, start and environment commands.

## Data model

| Model | Fields and relationships | Integrity rules |
|---|---|---|
| User | AbstractUser plus role, display_name, skills JSON list, private resume, company_name, company_description | Unique login username; database constraint allows Candidate/Employer only |
| Job | employer FK, title, description, required_skills JSON list | Nonempty title/description validated in services; protected employer reference |
| Application | candidate FK, job FK, status, created_at | Unique candidate/job pair; DB permits exactly Pending, Interviewing, Rejected, Accepted |
| Slot | employer FK, job FK, aware start/end | Service requires future and exactly 30 minutes; DB requires positive duration |
| Booking | application OneToOne, slot OneToOne, created_at | DB uniqueness on both sides; protected references |

`Slot.job` supplies the job dependency described by FP-EMP-2; slot creation validates job ownership. Booking eligibility is employer-wide: a candidate application can book a slot associated with a different job of the same employer. No same-job restriction is added to FP-SCHED-2. The job relation is an explicit interpretation of the dependency wording, not a claim that the course unambiguously specified that relation.

Job deletion requires no applications and no associated slots. A dependency produces 409 without changes. Transactional checks and PROTECT foreign keys provide separate safeguards. No public user-deletion operation exists.

## Authentication and authorization

Username is the unique login identifier; email is optional, not a second login identifier. Registration accepts only Candidate/Employer. Passwords have at least eight characters and use Django's configured password hasher. Serializers never expose password hashes, session secrets or signing keys.

Registration and API login trim and NFKC-normalize usernames consistently, then validate the normalized username length before database access. Passwords are literal: neither registration nor login trims them. Registration rejects passwords containing line breaks, because the browser sign-in form is a single-line input. Optional email is normalized (domain lowercased) before its 254-character limit is checked. Browser auth inputs carry no native `maxlength`, which counts UTF-16 units; the server enforces limits in code points. Raw-text resumes preserve leading and trailing whitespace. HTML edits normalize browser line endings to LF and preserve the stored text when the visible resume is unchanged. The API stores the submitted text directly.

Candidates may read/update only their own profile, skills, raw-text resume and applications. They can apply but cannot change application status. Employers may edit only their own company/jobs, view only their jobs' applicants, change only those applications' status, and create/delete only their own availability. Employers cannot read raw-text resumes even for their own applicants. Applicant responses include identity, skills, score, status and booking, with resume omitted.

Services check role before protected object access and check ownership before mutation or private output. Unauthenticated API operations return 401; wrong role/owner returns 403; missing objects the caller could otherwise access return 404. HTML redirects unauthenticated callers to login and renders domain errors with their status. CSRF/method rejection are separate framework protections. Validation returns 400; business conflicts return 409.

Session cookies are HTTP-only and SameSite=Lax. `recruit/middleware.py` checks authentication on resolved protected routes after session/auth middleware and before CSRF: unauthenticated protected writes retain the required API 401 or HTML login redirect, even without a CSRF token. Its explicit public route allowlist includes only home, login, register, api-csrf, api-login, api-register and health. Public login/registration and authenticated protected writes still require CSRF; the middleware does not exempt any view from CSRF. Clients call GET `/api/csrf/`, retain cookies, and send `X-CSRFToken`; refetch after login because Django rotates the token. HTML forms include CSRF fields. Logout is POST-only.

## HTML screens and routes

| Route | Purpose |
|---|---|
| GET `/` | Public introduction and account links |
| GET/POST `/register/`, `/login/`; POST `/logout/` | Registration and session lifecycle |
| GET `/dashboard/` | Candidate: all jobs ranked by score; employer: own jobs/application overview |
| GET `/profile/` | Redirect Candidate to own numbered profile |
| GET/POST `/profile/<id>/` | Own candidate profile, skills and private resume |
| GET/POST `/company/` | Own employer company |
| GET/POST `/jobs/new/` | Create job |
| GET `/jobs/<id>/` | Candidate job detail/apply; owner employer detail/ranked applicants |
| GET/POST `/jobs/<id>/edit/` | Edit owned job |
| POST `/jobs/<id>/delete/`, `/jobs/<id>/apply/` | Delete owned job / candidate application |
| GET `/applications/`, `/applications/<id>/` | Authorized list/detail |
| POST `/applications/<id>/status/`, `/applications/<id>/book/` | Employer status update / Candidate booking with slot_id |
| GET/POST `/slots/`; POST `/slots/<id>/delete/` | Employer availability management |

Application detail shows the booking to both authorized roles. Candidate choices appear when Interviewing and unbooked. Forms preserve bound values and show errors. Datetime-local inputs are interpreted in Asia/Shanghai, explicitly labeled UTC+08:00.

## JSON API

Bodies must be JSON objects; malformed JSON or non-object bodies return 400. Serializers enumerate allowed output fields. POST update endpoints replace the named editable fields, never arbitrary model properties.

JSON decoding failures, integer digit-limit failures and parser recursion-limit failures return a structured 400 response. A valid decoded body can still be rejected by the endpoint's field validation.

| Endpoint | Methods and result |
|---|---|
| `/api/csrf/` | GET csrfToken |
| `/api/register/` | POST username/password/role/display_name/optional email; user and session |
| `/api/login/`, `/api/logout/` | POST session start/end |
| `/api/me/` | GET own data; resume only for Candidate owner |
| `/api/candidates/<id>/` | GET/POST own profile; editable display_name/skills/resume |
| `/api/company/` | GET/POST own company_name/company_description |
| `/api/jobs/` | GET candidate ranked jobs or employer-owned jobs; POST job creation |
| `/api/jobs/<id>/` | GET/POST/DELETE with role and ownership |
| `/api/jobs/<id>/apply/` | POST creates Pending; duplicate 409 |
| `/api/jobs/<id>/applicants/` | GET owner-only ranked applicants |
| `/api/applications/` | GET role-filtered list |
| `/api/applications/<id>/` | GET authorized detail; POST employer status |
| `/api/applications/<id>/book/` | POST slot_id, returns booking |
| `/api/slots/` | GET employer own slots, or Candidate's own application_id query for open employer inventory; POST employer job_id/start/end |
| `/api/slots/<id>/` | DELETE own unbooked slot |
| `/health/` | GET database connectivity status/vendor |

Candidate slot listing identifies open employer inventory, not a grant of booking eligibility. Booking rechecks every condition. Browser booking intervals show a next-day end date and retain nonzero seconds or fractional seconds. API timestamp strings require Z or an explicit whole-second timezone offset, with minute and second components from 00 to 59; naive timestamps are rejected. The HTML availability form applies the same offset check when a typed value includes an offset; its `datetime-local` value without an offset is read as Asia/Shanghai. Single-line fields (job title, display name, company name) reject line breaks so their one-line browser inputs round-trip them. Values stored before that rule are migrated once (`recruit/migrations/0002_single_line_fields.py`): each run of line breaks becomes one space and the result is trimmed; values without line breaks are unchanged. Business input rejects NUL strings, unpaired Unicode surrogates and bounds text/list sizes; passwords are limited to 4096 characters. Timestamps must remain representable when converted to database UTC and the display timezone; slots must additionally be in the future.

## Matching and skills

Candidate and required skills are JSON lists. Inputs accept a string list or comma-separated form text. HTML editors also accept a JSON array so that a skill containing a comma or newline can round-trip. A previously stored skill expanded by lowercasing may be retained on a later edit. Services validate list/entry sizes, trim whitespace, lowercase, remove empty/duplicate values and persist normalized sorted values. The matching function independently normalizes inputs.

For normalized sets C and R, `recruit/matching.py::match_score` returns 100 when R is empty; otherwise integer floor `100 * len(C & R) / len(R)`. Resume text is never an input. Candidate jobs sort by descending score, case-folded title (Unicode `casefold()`), stable job ID. Employer applicants sort by descending score, case-folded candidate display name, stable candidate ID. Both use the same scoring function and include zero-score rows.

## Booking transaction and concurrency

`services.book_slot` uses transaction.atomic: require Candidate; lock application with select_for_update; check owner; lock slot; check same employer, unbooked slot, no existing application booking, Interviewing status, future start; insert Booking and commit. Failure rolls back without partial associations.

Slot creation validates time and duration, locks its owned job, then rechecks that the start is still in the future. This prevents a database lock wait from producing past availability after an initially valid request.

Lock order is application then slot. Status updates share the application lock; slot deletion shares the slot lock. The two OneToOne uniqueness constraints guard both ends at the database layer. A shared-slot loser receives 409 `Slot already booked`; a second slot for an already booked application receives 409 `Application already has a booking`. Moving status away from Interviewing changes only status: existing booking and slot occupation remain.

Available-slot queries exclude bookings and past starts. Employer management can show a slot marked booked, but not as an available candidate choice. PostgreSQL uses row locks under default READ COMMITTED. SQLite development uses IMMEDIATE transactions and serializes writers more broadly; it does not provide PostgreSQL row-lock semantics. Unit tests exercise conflict handling; separate PostgreSQL synchronization tests must verify actual competing transactions. No PostgreSQL pass is claimed solely from SQLite runs.

## Seed data

`python manage.py seed_demo --reset` flushes the entire configured application database and creates fictional local demo records. Use only an expendable local/demo database. Without reset, a populated database is rejected. `--base-date YYYY-MM-DD` chooses a future 09:00 Shanghai anchor; default seven days after local date. Given the same anchor, accounts, skills, jobs, states, relationships and appointment times repeat; password salts and creation timestamps intentionally differ.

All derived slot timestamps are validated before a reset, including the next-day slot. Reset and replacement seed records share a transaction; exceptions roll back both, preserving the previous state.

Candidates alice (Python/SQL), bob (Python), robin (Rust) and Employers north/south yield five users, five jobs, six applications covering four states, and three future slots. Against Data Engineer (Python/SQL), scores are 100/50/0. Empty-requirement Open Application gives 100. Alice and Bob are Interviewing for Data Engineer, unbooked, and eligible to race for slot 1. All emails use example.test. Demo credentials are public and local-only.

## Security and limitations

Django password hashing/authentication, ORM bound parameters, CSRF protection and template autoescaping are used. No raw query concatenation or user-controlled rich HTML is supported. Editable fields are explicitly selected, so callers cannot set role/owner/status/booking through unrelated update operations. Authorization lives in services, independent of UI buttons.

Signing key comes from DJANGO_SECRET_KEY or a random per-installation DJANGO_SECRET_FILE (default ignored data/django-secret), created privately and shared by workers. It is not a committed shared fallback key. DEBUG defaults off, hosts are allowlisted, and frame/MIME protections are enabled. Local HTTP does not use production secure-cookie/HTTPS settings; public production hosting would need a separate deployment review.

Tests use isolated database fixtures and no real third-party services. No optional AI, cancellation/rescheduling, PDF parsing, external notifications, cloud production hosting or admin role is promised. Verification state, member understanding, formal submission and official grading are separate from implementation.
