# Pairwise — recruiting and candidate matching

A locally runnable recruiting platform for CSC4801. Candidates maintain private profiles, see deterministic skill matches, apply once, and book interviews. Employers manage their company, jobs, applicants and 30-minute availability.

## Quick start

Follow [INSTALL.md](INSTALL.md) for complete prerequisites, Docker, migration, reset/seed, test and troubleshooting commands. One Docker image includes PostgreSQL 15 and every application/test dependency; no external API or paid credential is required.

```sh
docker build -t pairwise:local .
docker volume create pairwise-data
docker run --pull=never -d --name pairwise --memory=1g --cpus=2 -p 127.0.0.1:8080:8080 -v pairwise-data:/data pairwise:local
docker exec pairwise python scripts/wait_ready.py
docker exec pairwise python manage.py seed_demo --reset
docker exec pairwise python -m pytest -q
```

The wait command verifies `/health/` before seed/test. Open `http://127.0.0.1:8080/`. Reset only expendable local/demo data.

## Demo accounts

| Role | Usernames | Local/demo-only password |
|---|---|---|
| Candidate | `alice`, `bob`, `robin` | `Pairwise-demo-2026!` |
| Employer | `north`, `south` | `Pairwise-demo-2026!` |

The data is fictional. The seed covers 100/50/0 skill overlap, empty required skills -> 100, all four application statuses, and two Interviewing candidates eligible for one available slot. The moving default keeps slots in the future; `--base-date` pins a future date for repeatable timestamps.

## Architecture summary

Django 5.2.19 serves HTML and same-origin JSON endpoints; both call the same authorization/business services. PostgreSQL persists data and enforces unique applications/bookings. Booking locks the application and then the slot in one transaction. Django templates escape user text; session authentication and CSRF protect writes. Gunicorn and PostgreSQL run as an unprivileged OS user in one container; the database has no exposed TCP port. See [SPEC.md](SPEC.md).

## Running unit tests

`docker exec pairwise python -m pytest -q` runs the complete suite against an isolated PostgreSQL test database and exits nonzero on failure. Service and scoring tests are supplemented by HTTP/security/seed tests and two synchronized booking races and a controlled-clock PostgreSQL lock-wait test. Lightweight SQLite development explicitly skips all three PostgreSQL-specific tests; that is not PostgreSQL concurrency evidence. See [verification](docs/VERIFICATION.md) and [independent audit](docs/INDEPENDENT_AUDIT.md) for actual results and limitations.

## Requirement–test mapping

Named tests below exercise this implementation rather than the starter's placeholder functions. Additional validation and permission cases are in the same test files. Nonfunctional obligations cite their evidence; implementation alone does not establish a public submission or member understanding.

| ID | Observable behavior / obligation | Implementation | Named tests / verification evidence |
|---|---|---|---|
| FP-ARCH-1 | Full-stack browser/server/relational database | `config/settings.py; recruit/views.py; Dockerfile` | INSTALL.md; docs/VERIFICATION.md |
| FP-AUTH-1 | Registration and sessions | `recruit/services.py; recruit/views.py` | tests/unit/test_auth.py::test_fp_auth_1_registration_supports_exact_application_roles; tests/unit/test_auth.py::test_fp_auth_1_duplicate_identifier_is_rejected_without_extra_user; tests/test_http.py::test_fp_auth_1_http_registration_login_logout_and_invalid_password; tests/test_audit_regressions.py::test_fp_auth_1_html_registration_preserves_literal_password; tests/test_audit_regressions.py::test_fp_auth_1_api_login_uses_registration_username_normalization; tests/test_audit_regressions.py::test_fp_auth_1_normalized_username_must_fit_database_field; tests/test_peer_reviews_dec04.py; tests/test_issue39_server_logout.py; tests/test_issue40_session_nul.py; tests/test_issue38_email_maxlength.py::test_register_email_input_has_no_native_maxlength |
| FP-AUTH-2 | Salted password hashing and secret exclusion | `recruit/services.py; config/settings.py` | tests/unit/test_auth.py::test_fp_auth_2_password_is_salted_and_verifiable; tests/test_http.py::test_fp_auth_2_api_and_html_never_expose_password_material |
| FP-AUTH-3 | 401/login redirect, forbidden 403, missing 404 | `recruit/services.py; recruit/views.py; recruit/middleware.py` | tests/unit/test_auth.py::test_fp_auth_3_service_distinguishes_unauthenticated_forbidden_and_missing; tests/test_http.py::test_fp_auth_3_api_and_html_status_contracts; tests/test_http.py::test_fp_auth_3_anonymous_write_reports_authentication_before_csrf; tests/unit/test_profile_access.py::test_fp_auth_3_foreign_profile_denied_before_lookup; tests/test_audit_access_and_ranking.py; tests/test_issue37_owner_filters.py; tests/test_issue34_charset.py::test_non_text_charset_does_not_500 |
| FP-CAN-1 | Private profile and raw-text resume | `recruit/services.py; recruit/views.py` | tests/unit/test_workflows.py::test_fp_can_1_profile_and_private_resume_rules; tests/test_http.py::test_fp_can_1_owner_can_replace_profile_resume_but_every_other_actor_is_forbidden; tests/test_audit_regressions.py::test_fp_can_1_html_resume_preserves_submitted_raw_text; tests/test_edit_roundtrips.py; tests/test_issue46_candidate_skills_edit.py::test_browser_skills_edit_is_saved_and_changes_match_score; tests/test_peer_reviews_dec04.py::test_single_line_profile_fields_reject_line_breaks; tests/test_issue27_stored_multiline.py::test_migration_policy_for_names_and_untouched_values |
| FP-CAN-2 | All jobs with shared score and deterministic ordering | `recruit/services.py; recruit/matching.py` | tests/unit/test_workflows.py::test_fp_can_2_recommendations_preserve_fields_and_rank_all_jobs; tests/test_http.py::test_fp_can_2_dashboard_and_api_share_scores_and_render_required_fields; tests/test_peer_reviews_dec04.py::test_job_card_text_column_can_shrink_and_company_label_wraps; tests/test_issue42_dashboard_score.py::test_dashboard_card_renders_each_jobs_match_score |
| FP-CAN-3 | Pending application, duplicate rejection and ownership | `recruit/services.py; recruit/models.py` | tests/unit/test_workflows.py::test_fp_can_3_pending_duplicate_and_application_owner; tests/test_http.py::test_fp_can_3_application_list_detail_status_and_privacy; tests/test_issue44_employer_label.py::test_applications_list_shows_each_employer_company_name |
| FP-EMP-1 | Own company profile | `recruit/services.py; recruit/views.py` | tests/unit/test_workflows.py::test_fp_emp_1_company_profile; tests/test_http.py::test_fp_emp_1_company_view_update_and_wrong_role; tests/test_issue45_company_description.py::test_browser_company_description_edit_is_saved; tests/test_peer_reviews_dec04.py::test_single_line_profile_fields_reject_line_breaks; tests/test_issue27_stored_multiline.py::test_migration_policy_for_names_and_untouched_values |
| FP-EMP-2 | Owned job CRUD and protected deletion | `recruit/services.py; recruit/models.py` | tests/unit/test_workflows.py::test_fp_emp_2_job_validation_and_deletion; tests/unit/test_workflows.py::test_fp_emp_2_job_with_application_cannot_be_deleted; tests/unit/test_workflows.py::test_fp_emp_2_job_with_slot_cannot_be_deleted; tests/test_http.py::test_fp_emp_2_http_job_crud_and_cross_owner_rejection; tests/test_edit_roundtrips.py; tests/test_peer_reviews_dec04.py; tests/test_issue27_stored_multiline.py |
| FP-EMP-3 | Sorted applicants and exact status choices | `recruit/services.py; recruit/views.py` | tests/unit/test_workflows.py::test_fp_emp_3_applicant_fields_order_status_and_role; tests/test_http.py::test_fp_emp_3_applicants_show_match_status_booking_without_private_resume; tests/test_audit_access_and_ranking.py; tests/test_issue35_job_page_snapshot.py; tests/test_issue36_applicant_identity.py; tests/test_issue43_applicant_status.py::test_applicant_row_preselects_current_status |
| FP-MATCH-1 | Normalization, floor, four examples, both tie rules | `recruit/matching.py; recruit/services.py` | tests/unit/test_matching.py::test_fp_match_1_examples_normalization_and_floor; tests/unit/test_workflows.py::test_fp_match_1_both_tie_breakers; tests/test_audit_access_and_ranking.py; tests/test_edit_roundtrips.py; tests/test_issue31_tiebreak_order.py; tests/test_issue41_casefold.py |
| FP-MATCH-2 | Optional AI enhancement is not implemented | N/A | N/A |
| FP-SCHED-1 | Future 30-minute slots and booked-slot restrictions | `recruit/services.py; recruit/forms.py` | tests/unit/test_scheduling.py::test_fp_sched_1_slot_creation_timezones_and_deletion; tests/unit/test_scheduling.py::test_fp_sched_1_invalid_slots; tests/test_http.py::test_fp_sched_1_booked_slots_are_hidden_and_not_deletable; tests/test_audit_regressions.py::test_fp_sched_1_creation_rechecks_future_after_waiting_for_job_lock; tests/test_audit_lock_wait.py::test_fp_sched_1_postgres_lock_wait_cannot_create_past_availability; tests/test_slot_timezones.py; tests/test_audit_object_ids.py::test_slot_creation_rejects_fractional_job_id_without_creating_slot; tests/test_schedule_intervals_dec03.py; tests/test_audit_access_and_ranking.py::test_slot_form_and_service_check_job_owner_before_time_fields; tests/test_peer_reviews_dec04.py; tests/test_issue47_slot_delete.py::test_browser_slot_delete_removes_only_that_slot |
| FP-SCHED-2 | Eligibility, all-or-nothing booking and retained reservation | `recruit/services.py; recruit/models.py` | tests/unit/test_scheduling.py::test_fp_sched_2_eligible_booking; tests/unit/test_scheduling.py::test_fp_sched_2_ineligible_status_cannot_partially_book; tests/unit/test_scheduling.py::test_fp_sched_2_ineligible_owner_employer_and_past_slot; tests/test_http.py::test_fp_sched_2_booking_visible_to_both_parties_and_retained_after_status_change; tests/test_audit_object_ids.py; tests/test_schedule_intervals_dec03.py; tests/test_audit_access_and_ranking.py::test_ineligible_application_is_decided_before_slot_lookup |
| FP-SCHED-3 | Row locks and unique booking constraints | `recruit/services.py; recruit/models.py` | tests/unit/test_scheduling.py::test_fp_sched_3_conflict_contract; tests/test_postgres_concurrency.py::test_fp_sched_3_postgres_same_slot_exactly_one_winner; tests/test_postgres_concurrency.py::test_fp_sched_3_postgres_one_application_cannot_win_two_slots |
| FP-SEC-1 | Object authorization despite request-ID changes | `recruit/services.py; recruit/views.py` | tests/unit/test_workflows.py::test_fp_can_1_profile_and_private_resume_rules; tests/test_http.py::test_fp_sec_1_booking_using_another_candidate_application_is_forbidden; tests/test_http.py::test_fp_emp_2_http_job_crud_and_cross_owner_rejection |
| FP-SEC-2 | ORM uses bound SQL values | `recruit/services.py; recruit/models.py` | tests/test_security.py::test_fp_sec_2_sql_metacharacters_remain_bound_values; tests/test_security.py::test_fp_sec_2_identifier_injection_does_not_bypass_object_access |
| FP-SEC-3 | Default HTML escaping, no user HTML interpretation | `recruit/templates/recruit/` | tests/test_security.py::test_fp_sec_3_all_user_content_is_escaped_in_real_html; tests/test_security.py::test_fp_sec_3_applicant_identity_and_skills_are_escaped_and_resume_is_absent |
| FP-SEC-4 | No real secrets/services; isolated test databases | `config/settings.py; tests/conftest.py; .env.example` | tests/test_security.py::test_fp_sec_4_database_is_an_isolated_test_database; tests/test_http.py::test_fp_sec_4_authenticated_mutations_still_require_valid_csrf; docs/VERIFICATION.md |
| FP-PROC-1 | Accurate architecture and member implementation understanding | `SPEC.md` | SPEC.md; docs/DEMO.md (member rehearsal remains to be performed) |
| FP-DOC-1 | Documented reproducible install/run flow | `INSTALL.md; Dockerfile; scripts/container_entrypoint.py` | INSTALL.md; docs/VERIFICATION.md; tests/test_issue32_33_container_config.py |
| FP-DOC-2 | Complete requirement map and repository guide | `README.md` | README.md; scripts/check_delivery.py |
| FP-DOC-3 | Resettable fictional demo scenarios | `recruit/management/commands/seed_demo.py` | tests/test_seed.py::test_fp_doc_3_seed_is_resettable_and_contains_all_required_scenarios; tests/test_audit_regressions.py::test_fp_doc_3_invalid_seed_date_cannot_erase_existing_data; tests/test_audit_regressions.py::test_fp_doc_3_failed_seed_rolls_back_reset_and_new_records |
| FP-TEST-1 | Actual business tests, noninteractive complete command | `tests/; pytest.ini` | python -m pytest -q; docs/VERIFICATION.md; tests/test_audit_regressions.py::test_api_parser_limits_return_validation_error_instead_of_500 |
| FP-SUB-1 | Fixed public main commit and runnable image | `Dockerfile; INSTALL.md` | Windows Docker evidence: docs/VERIFICATION.md. Team repository and live labels configured; exact publication commit and course submission receipt are recorded separately. |

## Documents

- [Installation](INSTALL.md), [implementation specification](SPEC.md), [verification](docs/VERIFICATION.md) and [independent audit](docs/INDEPENDENT_AUDIT.md).
- [Demo and code walkthrough](docs/DEMO.md), [audit playbook](docs/AUDIT_PLAYBOOK.md), [internal grading strategy](docs/高分策略与实施计划.md).
- [Official contract](docs/course-contract/README.md), [audit procedure](docs/course-contract/PEER_REVIEW.md).
- Official Issue Form is included under `.github/`; all 10 official audit labels have been imported into the team repository.

## Team and provenance

Course Group 09, team **Pairwise**. The official group assignment lists 陈明浩, 方新宇 and 赵润楷. Repository: [fatmmouse/CSC4801_Team_Pairwise](https://github.com/fatmmouse/CSC4801_Team_Pairwise).

Individual contributions and implementation rehearsals must reflect actual participation. All members still need to rehearse explaining and safely modifying the code before presentation.

Started from [the course starter](https://github.com/sra-research/CSC4801_TeamA), baseline `2f897f9a236879cc778a204d3584e99dc671648d`. The `course-template` remote is a read-only source, not this team's submission destination.

## Known limitations and scope

- Local coursework/demo environment; not a production hosting configuration. No outbound mail, file/PDF upload, external AI, search, or optional recommendation feature.
- Core score and order follow the required formula, not resume text. Resumes are private even from employers.
- Slots reference a job for deletion dependencies, while booking eligibility is based on the same employer as required; another job at that employer does not disqualify a candidate.
- The team repository is public and all 10 official audit labels are configured. The fixed-commit course submission, audit-window activity, and member rehearsals remain separate course steps. Local tests do not establish official grades.
