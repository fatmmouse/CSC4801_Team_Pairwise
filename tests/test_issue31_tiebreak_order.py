"""Issue #31 (FP-TEST-1 / FP-MATCH-1): pin both tie-breakers for equal scores.

Each test isolates one documented rule so that reversing the identifier order
or making the name comparison case-sensitive fails independently.
"""
import pytest

from recruit import services
from recruit.models import Application, Job, User


pytestmark = pytest.mark.django_db


def _same_score_job(employer, title):
    return Job.objects.create(employer=employer, title=title, description='tie', required_skills=['Python', 'SQL'])


def test_ranked_jobs_title_tie_break_is_case_insensitive(people):
    # Case-sensitive comparison puts 'Zeta' before 'alpha' (uppercase sorts first).
    upper_late = _same_score_job(people.employer, 'Zeta')
    lower_early = _same_score_job(people.employer, 'alpha')
    rows = [row.pk for row in services.ranked_jobs(people.alice)]
    assert rows == [lower_early.pk, upper_late.pk]


def test_ranked_jobs_equal_titles_use_ascending_id(people):
    first = _same_score_job(people.employer, 'Same Title')
    second = _same_score_job(people.other_employer, 'same title')
    third = _same_score_job(people.employer, 'SAME TITLE')
    rows = [row.pk for row in services.ranked_jobs(people.alice)]
    assert rows == [first.pk, second.pk, third.pk]


def _candidate(username, display_name):
    return User.objects.create(username=username, role='Candidate', display_name=display_name, skills=['Python', 'SQL'])


def test_ranked_applicants_name_tie_break_is_case_insensitive(people, job):
    upper_late = Application.objects.create(candidate=_candidate('c1', 'Zed'), job=job)
    lower_early = Application.objects.create(candidate=_candidate('c2', 'amy'), job=job)
    rows = [row.pk for row in services.ranked_applicants(people.employer, job.pk)]
    assert rows == [lower_early.pk, upper_late.pk]


def test_ranked_applicants_equal_names_use_ascending_candidate_id(people, job):
    first = _candidate('c1', 'Pat')
    second = _candidate('c2', 'pat')
    third = _candidate('c3', 'PAT')
    # Create applications in reverse so application id order differs from candidate id order.
    Application.objects.create(candidate=third, job=job)
    Application.objects.create(candidate=second, job=job)
    Application.objects.create(candidate=first, job=job)
    rows = [row.candidate_id for row in services.ranked_applicants(people.employer, job.pk)]
    assert rows == [first.pk, second.pk, third.pk]


def test_api_job_and_applicant_lists_expose_tie_break_order(client, people, job):
    job.title = 'zeta'
    job.save()
    alpha_upper = _same_score_job(people.employer, 'Alpha')
    alpha_lower = _same_score_job(people.employer, 'alpha')
    client.force_login(people.alice)
    ids = [row['id'] for row in client.get('/api/jobs/').json()['jobs']]
    assert ids == [alpha_upper.pk, alpha_lower.pk, job.pk]

    b_upper = _candidate('c1', 'Bea')
    b_lower = _candidate('c2', 'bea')
    a = _candidate('c3', 'ZOE')
    Application.objects.create(candidate=a, job=job)
    Application.objects.create(candidate=b_lower, job=job)
    Application.objects.create(candidate=b_upper, job=job)
    client.force_login(people.employer)
    body = client.get(f'/api/jobs/{job.pk}/applicants/').json()['applications']
    assert [row['candidate']['id'] for row in body] == [b_upper.pk, b_lower.pk, a.pk]
