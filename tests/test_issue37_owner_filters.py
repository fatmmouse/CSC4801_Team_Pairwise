"""Issue #37 (FP-TEST-1 / FP-AUTH-3): every list endpoint returns only the caller's rows.

Covers the six list surfaces: jobs, applications and slots, each as HTML and API.
Both owners have rows, so dropping an owner predicate leaks the other account's data.
"""
from datetime import timedelta

import pytest
from django.utils import timezone

from recruit.models import Application, Job, Slot


pytestmark = pytest.mark.django_db


@pytest.fixture
def world(people):
    north_job = Job.objects.create(employer=people.employer, title='North Role', description='n', required_skills=['Python'])
    south_job = Job.objects.create(employer=people.other_employer, title='South Role', description='s', required_skills=['Python'])
    alice_app = Application.objects.create(candidate=people.alice, job=north_job, status='Interviewing')
    bob_app = Application.objects.create(candidate=people.bob, job=south_job, status='Interviewing')
    start = timezone.now() + timedelta(days=3)
    north_slot = Slot.objects.create(employer=people.employer, job=north_job, start=start, end=start + timedelta(minutes=30))
    south_slot = Slot.objects.create(employer=people.other_employer, job=south_job, start=start, end=start + timedelta(minutes=30))
    return {
        'jobs': {people.employer.pk: north_job.pk, people.other_employer.pk: south_job.pk},
        'apps': {people.alice.pk: alice_app.pk, people.bob.pk: bob_app.pk,
                 people.employer.pk: alice_app.pk, people.other_employer.pk: bob_app.pk},
        'slots': {people.employer.pk: north_slot.pk, people.other_employer.pk: south_slot.pk},
    }


def _employers(people):
    return [people.employer, people.other_employer]


def _everyone(people):
    return [people.alice, people.bob, people.employer, people.other_employer]


def test_html_dashboard_jobs_list_is_owner_scoped(client, people, world):
    for employer in _employers(people):
        client.force_login(employer)
        response = client.get('/dashboard/')
        assert response.status_code == 200
        assert [job.pk for job in response.context['jobs']] == [world['jobs'][employer.pk]]


def test_html_dashboard_applications_list_is_owner_scoped(client, people, world):
    for user in _everyone(people):
        client.force_login(user)
        response = client.get('/dashboard/')
        assert [app.pk for app in response.context['applications']] == [world['apps'][user.pk]]


def test_api_jobs_list_is_owner_scoped_for_employers(client, people, world):
    for employer in _employers(people):
        client.force_login(employer)
        rows = client.get('/api/jobs/').json()['jobs']
        assert [row['id'] for row in rows] == [world['jobs'][employer.pk]]
        assert {row['employer_id'] for row in rows} == {employer.pk}


def test_html_applications_list_is_owner_scoped(client, people, world):
    for user in _everyone(people):
        client.force_login(user)
        response = client.get('/applications/')
        assert response.status_code == 200
        assert [app.pk for app in response.context['applications']] == [world['apps'][user.pk]]


def test_api_applications_list_is_owner_scoped(client, people, world):
    for user in _everyone(people):
        client.force_login(user)
        rows = client.get('/api/applications/').json()['applications']
        assert [row['id'] for row in rows] == [world['apps'][user.pk]]


def test_html_slots_list_is_owner_scoped(client, people, world):
    for employer in _employers(people):
        client.force_login(employer)
        response = client.get('/slots/')
        assert response.status_code == 200
        assert [slot.pk for slot in response.context['slots']] == [world['slots'][employer.pk]]


def test_api_slots_list_is_owner_scoped(client, people, world):
    for employer in _employers(people):
        client.force_login(employer)
        rows = client.get('/api/slots/').json()['slots']
        assert [row['id'] for row in rows] == [world['slots'][employer.pk]]
        assert {row['employer_id'] for row in rows} == {employer.pk}
    # A candidate sees only slots of the employer behind their own application.
    client.force_login(people.alice)
    rows = client.get('/api/slots/', {'application_id': world['apps'][people.alice.pk]}).json()['slots']
    assert [row['id'] for row in rows] == [world['slots'][people.employer.pk]]
    assert client.get('/api/slots/', {'application_id': world['apps'][people.bob.pk]}).status_code in (403, 404)
