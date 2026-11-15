"""Observable HTML/API contracts; these supplement service-level unit tests."""
import json

import pytest
from django.test import Client
from django.urls import reverse

from recruit.models import Application, Booking, Job, Slot, User

pytestmark = pytest.mark.django_db


def send(client, name, data=None, *, args=(), method='post'):
    return getattr(client, method)(reverse(name, args=args), data=json.dumps(data or {}), content_type='application/json')


def test_fp_auth_1_http_registration_login_logout_and_invalid_password(client):
    data = {'username': 'http-user', 'display_name': 'HTTP Candidate', 'role': 'Candidate', 'password': 'Local-Only-9843!'}
    response = send(client, 'api-register', data)
    assert response.status_code == 201
    assert client.get(reverse('api-me')).json()['user']['username'] == 'http-user'
    assert send(client, 'api-logout').status_code == 200
    assert client.get(reverse('api-me')).status_code == 401
    assert send(client, 'api-login', {**data, 'password': 'incorrect'}).status_code == 401
    assert send(client, 'api-login', data).status_code == 200
    assert client.get(reverse('api-me')).status_code == 200


def test_fp_auth_1_html_session_lifecycle(client, people):
    assert client.get(reverse('dashboard')).status_code == 302
    response = client.post(reverse('login'), {'username': people.alice.username, 'password': 'Local-Test-Only-7831!'})
    assert response.status_code == 302
    assert client.get(reverse('dashboard')).status_code == 200
    assert client.post(reverse('logout')).status_code == 302
    assert client.get(reverse('dashboard')).status_code == 302


def test_fp_auth_2_api_and_html_never_expose_password_material(client, people):
    client.force_login(people.alice)
    for url in [reverse('api-me'), reverse('api-candidate', args=[people.alice.pk]), reverse('profile', args=[people.alice.pk]), reverse('dashboard')]:
        response = client.get(url)
        assert response.status_code == 200
        assert people.alice.password.encode() not in response.content
        assert b'Local-Test-Only-7831!' not in response.content
    assert 'password' not in client.get(reverse('api-me')).json()['user']


def test_fp_auth_3_api_and_html_status_contracts(client, people, job):
    endpoint = reverse('api-job', args=[job.pk])
    assert client.get(endpoint).status_code == 401
    client.force_login(people.other_employer)
    assert client.get(endpoint).status_code == 403
    assert client.get(reverse('job-edit', args=[job.pk])).status_code == 403
    client.force_login(people.employer)
    assert client.get(reverse('api-job', args=[999999])).status_code == 404
    assert client.get(reverse('job-edit', args=[999999])).status_code == 404


def test_fp_can_1_owner_can_replace_profile_resume_but_every_other_actor_is_forbidden(client, people):
    url = reverse('api-candidate', args=[people.alice.pk])
    client.force_login(people.alice)
    update = {'display_name': 'Alice New', 'skills': ['Python'], 'resume': 'New private raw text'}
    assert send(client, 'api-candidate', update, args=[people.alice.pk]).status_code == 200
    assert client.get(url).json()['user']['resume'] == update['resume']
    for user in [people.bob, people.employer, people.other_employer]:
        client.force_login(user)
        for method in ['get', 'post']:
            response = client.get(url) if method == 'get' else send(client, 'api-candidate', update, args=[people.alice.pk])
            assert response.status_code == 403
            assert update['resume'].encode() not in response.content
        assert client.get(reverse('profile', args=[people.alice.pk])).status_code == 403
    people.alice.refresh_from_db()
    assert people.alice.resume == update['resume']


def test_fp_can_2_dashboard_and_api_share_scores_and_render_required_fields(client, people, job):
    client.force_login(people.alice)
    response = client.get(reverse('api-jobs'))
    assert response.status_code == 200
    row = response.json()['jobs'][0]
    assert (row['title'], row['company_name'], row['required_skills'], row['description'], row['score']) == ('Data Engineer', 'North Studio', ['Python', 'SQL'], 'Build useful data systems.', 100)
    html = client.get(reverse('dashboard'))
    assert html.status_code == 200
    for text in ['Data Engineer', 'North Studio', 'Python', 'SQL', reverse('job-detail', args=[job.pk])]:
        assert text.encode() in html.content
    assert html.context['jobs'][0].score == row['score']
    job.delete()
    assert client.get(reverse('api-jobs')).json()['jobs'] == []


def test_fp_can_3_application_list_detail_status_and_privacy(client, people, job):
    client.force_login(people.alice)
    applied = send(client, 'api-apply', args=[job.pk])
    assert applied.status_code == 201
    application_id = applied.json()['application']['id']
    assert applied.json()['application']['status'] == 'Pending'
    assert send(client, 'api-apply', args=[job.pk]).status_code == 409
    assert Application.objects.count() == 1
    detail = client.get(reverse('api-application', args=[application_id])).json()['application']
    assert detail['job']['id'] == job.pk
    assert detail['job']['company_name'] == 'North Studio'
    assert detail['booking'] is None
    assert client.get(reverse('applications')).status_code == 200
    assert client.get(reverse('application-detail', args=[application_id])).status_code == 200
    assert send(client, 'api-application', {'status': 'Accepted'}, args=[application_id]).status_code == 403
    client.force_login(people.bob)
    assert client.get(reverse('api-applications')).json()['applications'] == []
    assert client.get(reverse('api-application', args=[application_id])).status_code == 403
    assert client.get(reverse('application-detail', args=[application_id])).status_code == 403


def test_fp_emp_1_company_view_update_and_wrong_role(client, people):
    client.force_login(people.employer)
    assert client.get(reverse('company')).status_code == 200
    assert send(client, 'api-company', {'company_name': 'Fresh Company', 'company_description': 'New description'}).status_code == 200
    user = client.get(reverse('api-company')).json()['user']
    assert (user['company_name'], user['company_description']) == ('Fresh Company', 'New description')
    client.force_login(people.alice)
    assert client.get(reverse('api-company')).status_code == 403
    assert client.get(reverse('company')).status_code == 403


def test_fp_emp_2_http_job_crud_and_cross_owner_rejection(client, people):
    client.force_login(people.employer)
    data = {'title': 'Backend Engineer', 'description': 'Build services', 'required_skills': ['Python']}
    created = send(client, 'api-jobs', data)
    assert created.status_code == 201
    job_id = created.json()['job']['id']
    assert client.get(reverse('job-detail', args=[job_id])).status_code == 200
    assert send(client, 'api-job', {**data, 'title': 'Revised Role'}, args=[job_id]).status_code == 200
    assert Job.objects.get(pk=job_id).title == 'Revised Role'
    client.force_login(people.other_employer)
    assert send(client, 'api-job', data, args=[job_id]).status_code == 403
    assert send(client, 'api-job', args=[job_id], method='delete').status_code == 403
    assert client.get(reverse('api-applicants', args=[job_id])).status_code == 403
    client.force_login(people.employer)
    assert send(client, 'api-job', args=[job_id], method='delete').status_code == 200
    assert not Job.objects.filter(pk=job_id).exists()


def test_fp_emp_3_applicants_show_match_status_booking_without_private_resume(client, people, job, interviewing, slot):
    client.force_login(people.alice)
    assert send(client, 'api-book', {'slot_id': slot.pk}, args=[interviewing.pk]).status_code == 201
    client.force_login(people.employer)
    response = client.get(reverse('api-applicants', args=[job.pk]))
    row = response.json()['applications'][0]
    assert row['candidate']['id'] == people.alice.pk
    assert row['candidate']['skills'] == ['Python', 'SQL']
    assert row['score'] == 100
    assert row['status'] == 'Interviewing'
    assert row['booking']['slot']['id'] == slot.pk
    assert 'resume' not in row['candidate']
    assert people.alice.resume.encode() not in response.content
    html = client.get(reverse('job-detail', args=[job.pk]))
    assert html.status_code == 200
    assert people.alice.resume.encode() not in html.content
    for status in ['Pending', 'Interviewing', 'Rejected', 'Accepted']:
        assert send(client, 'api-application', {'status': status}, args=[interviewing.pk]).status_code == 200
    assert send(client, 'api-application', {'status': 'Hired'}, args=[interviewing.pk]).status_code == 400


def test_fp_sched_1_booked_slots_are_hidden_and_not_deletable(client, people, interviewing, slot):
    client.force_login(people.alice)
    listing = reverse('api-slots') + f'?application_id={interviewing.pk}'
    assert [row['id'] for row in client.get(listing).json()['slots']] == [slot.pk]
    assert send(client, 'api-book', {'slot_id': slot.pk}, args=[interviewing.pk]).status_code == 201
    assert client.get(listing).json()['slots'] == []
    client.force_login(people.employer)
    assert send(client, 'api-slot', args=[slot.pk], method='delete').status_code == 409
    assert Slot.objects.filter(pk=slot.pk).exists()


def test_fp_sched_2_booking_visible_to_both_parties_and_retained_after_status_change(client, people, interviewing, slot):
    client.force_login(people.alice)
    assert send(client, 'api-book', {'slot_id': slot.pk}, args=[interviewing.pk]).status_code == 201
    url = reverse('api-application', args=[interviewing.pk])
    assert client.get(url).json()['application']['booking']['slot']['id'] == slot.pk
    client.force_login(people.employer)
    assert client.get(url).json()['application']['booking']['slot']['id'] == slot.pk
    assert send(client, 'api-application', {'status': 'Rejected'}, args=[interviewing.pk]).status_code == 200
    assert client.get(url).json()['application']['booking']['slot']['id'] == slot.pk
    client.force_login(people.alice)
    assert client.get(reverse('api-slots') + f'?application_id={interviewing.pk}').json()['slots'] == []
    assert Booking.objects.count() == 1


def test_fp_sec_1_booking_using_another_candidate_application_is_forbidden(client, people, interviewing, slot):
    client.force_login(people.bob)
    assert send(client, 'api-book', {'slot_id': slot.pk}, args=[interviewing.pk]).status_code == 403
    assert not Booking.objects.exists()


def test_fp_sec_4_csrf_protection_is_enforced_for_browser_and_json(people):
    client = Client(enforce_csrf_checks=True)
    assert client.post(reverse('login'), {'username': 'alice', 'password': 'Local-Test-Only-7831!'}).status_code == 403
    assert send(client, 'api-login', {'username': 'alice', 'password': 'Local-Test-Only-7831!'}).status_code == 403
    token = client.get(reverse('api-csrf')).json()['csrfToken']
    response = client.post(reverse('api-login'), data=json.dumps({'username': 'alice', 'password': 'Local-Test-Only-7831!'}), content_type='application/json', HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 200


@pytest.mark.parametrize('body', ['{broken-json', '[]', 'null', '"text"'])
def test_invalid_json_is_rejected_without_mutating_state(client, people, body):
    client.force_login(people.employer)
    response = client.post(reverse('api-jobs'), data=body, content_type='application/json')
    assert response.status_code == 400
    assert not Job.objects.exists()


@pytest.mark.parametrize('name,args,method,expected', [
    ('api-jobs', (), 'post', 401),
    ('api-job', (1,), 'delete', 401),
    ('api-slot', (1,), 'delete', 401),
    ('api-candidate', (1,), 'post', 401),
    ('api-company', (), 'post', 401),
    ('api-application', (1,), 'post', 401),
    ('api-book', (1,), 'post', 401),
    ('api-logout', (), 'post', 401),
    ('job-create', (), 'post', 302),
    ('job-delete', (1,), 'post', 302),
    ('slot-delete', (1,), 'post', 302),
    ('book', (1,), 'post', 302),
])
def test_fp_auth_3_anonymous_write_reports_authentication_before_csrf(name, args, method, expected):
    """FP-AUTH-3 requires anonymous requests to be 401 or a login redirect.

    A missing CSRF token must not turn this into the authenticated-forbidden
    outcome. Login and registration themselves still require CSRF protection.
    """
    client = Client(enforce_csrf_checks=True)
    response = getattr(client, method)(reverse(name, args=args), data={}, content_type='application/json' if name.startswith('api-') else 'application/x-www-form-urlencoded')
    assert response.status_code == expected
    if expected == 302:
        assert response.url.startswith(reverse('login'))
    assert not Job.objects.exists()


def test_fp_sec_4_login_and_registration_still_require_csrf_token():
    client = Client(enforce_csrf_checks=True)
    payload = {'username': 'csrf-user', 'display_name': 'CSRF User', 'role': 'Candidate', 'password': 'Local-Only-9843!'}
    assert client.post(reverse('register'), data=payload).status_code == 403
    assert client.post(reverse('api-register'), data=payload, content_type='application/json').status_code == 403
    assert client.post(reverse('login'), data=payload).status_code == 403
    assert client.post(reverse('api-login'), data=payload, content_type='application/json').status_code == 403
    assert not User.objects.exists()


def test_fp_sec_4_authenticated_mutations_still_require_valid_csrf(people):
    client = Client(enforce_csrf_checks=True)
    client.force_login(people.employer)
    payload = {'title': 'CSRF Protected Role', 'description': 'A real role', 'required_skills': []}
    response = client.post(reverse('api-jobs'), data=payload, content_type='application/json')
    assert response.status_code == 403
    assert not Job.objects.exists()
    token = client.get(reverse('api-csrf')).json()['csrfToken']
    response = client.post(reverse('api-jobs'), data=payload, content_type='application/json', HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 201
    job_id = response.json()['job']['id']
    assert client.delete(reverse('api-job', args=[job_id])).status_code == 403
    assert Job.objects.filter(pk=job_id).exists()
    response = client.delete(reverse('api-job', args=[job_id]), HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 200
    assert not Job.objects.exists()
