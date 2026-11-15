"""Independent audit reproductions, each tied to observable course behavior."""
from io import StringIO
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse
from django.utils import timezone

from recruit import services
from recruit.models import Slot, User
from tests.test_seed import demo_snapshot

pytestmark = pytest.mark.django_db


def test_fp_auth_1_html_registration_preserves_literal_password(client):
    password = '  Correct-Horse-Audit-2026!  '
    response = client.post(reverse('register'), {
        'username': 'literal-password', 'display_name': 'Literal Password',
        'role': 'Candidate', 'password': password,
    })
    assert response.status_code == 302
    account = get_user_model().objects.get(username='literal-password')
    assert account.check_password(password)
    assert not account.check_password(password.strip())
    assert client.post(reverse('logout')).status_code == 302
    response = client.post(reverse('login'), {'username': account.username, 'password': password})
    assert response.status_code == 302
    assert client.get(reverse('api-me')).json()['user']['id'] == account.pk


@pytest.mark.parametrize('resume', ['\n  Python project with indented bullets\n\n', '   ', '\tPython\nSQL\t'])
def test_fp_can_1_html_resume_preserves_submitted_raw_text(client, people, resume):
    client.force_login(people.alice)
    response = client.post(reverse('profile', args=[people.alice.pk]), {
        'display_name': people.alice.display_name, 'skills_text': 'Python, SQL',
        'resume': resume,
    })
    assert response.status_code == 302
    people.alice.refresh_from_db()
    assert people.alice.resume == resume
    assert client.get(reverse('api-candidate', args=[people.alice.pk])).json()['user']['resume'] == resume


@pytest.mark.parametrize('username', ['  auditspace  ', 'Ａｌｉｃｅ'])
def test_fp_auth_1_api_login_uses_registration_username_normalization(client, username):
    password = 'Local-Audit-Only-2026!'
    response = client.post(reverse('api-register'), {
        'username': username, 'display_name': 'Normalization audit',
        'role': 'Candidate', 'password': password,
    }, content_type='application/json')
    assert response.status_code == 201
    account_id = response.json()['user']['id']
    assert client.post(reverse('api-logout'), {}, content_type='application/json').status_code == 200
    response = client.post(reverse('api-login'), {'username': username, 'password': password}, content_type='application/json')
    assert response.status_code == 200
    assert response.json()['user']['id'] == account_id


def test_fp_auth_1_normalized_username_must_fit_database_field(client):
    client.raise_request_exception = False
    response = client.post(reverse('api-register'), {
        'username': 'ﬀ' * 100, 'display_name': 'Expansion audit',
        'role': 'Candidate', 'password': 'Local-Audit-Only-2026!',
    }, content_type='application/json')
    assert response.status_code == 400
    assert not User.objects.exists()


@pytest.mark.parametrize('body', [
    '{"unused":' + '9' * 4301 + '}',
    '{"unused":' + '[' * 2000 + '0' + ']' * 2000 + '}',
])
def test_api_parser_limits_return_validation_error_instead_of_500(client, body):
    client.raise_request_exception = False
    response = client.post(reverse('api-login'), data=body, content_type='application/json')
    assert response.status_code == 400
    assert 'error' in response.json()


@pytest.mark.django_db(transaction=True)
def test_fp_doc_3_invalid_seed_date_cannot_erase_existing_data():
    call_command('seed_demo', reset=True, base_date='2099-03-01', stdout=StringIO())
    before = demo_snapshot()
    with pytest.raises(CommandError):
        call_command('seed_demo', reset=True, base_date='9999-12-31', stdout=StringIO())
    assert demo_snapshot() == before


@pytest.mark.django_db(transaction=True)
def test_fp_doc_3_failed_seed_rolls_back_reset_and_new_records(monkeypatch):
    call_command('seed_demo', reset=True, base_date='2099-03-01', stdout=StringIO())
    before = demo_snapshot()

    def unavailable_storage(*args, **kwargs):
        raise RuntimeError('Simulated database write failure')

    monkeypatch.setattr(Slot.objects, 'create', unavailable_storage)
    with pytest.raises(RuntimeError, match='Simulated database write failure'):
        call_command('seed_demo', reset=True, base_date='2099-03-01', stdout=StringIO())
    assert demo_snapshot() == before


def test_fp_sched_1_creation_rechecks_future_after_waiting_for_job_lock(people, job, monkeypatch):
    before_wait = timezone.now()
    start = before_wait + timedelta(seconds=1)
    current = [before_wait]
    monkeypatch.setattr(services.timezone, 'now', lambda: current[0])
    original = services.owned_job

    def acquire_after_start(*args, **kwargs):
        result = original(*args, **kwargs)
        current[0] = start + timedelta(seconds=1)
        return result

    monkeypatch.setattr(services, 'owned_job', acquire_after_start)
    with pytest.raises(services.DomainError) as error:
        services.create_slot(people.employer, {'job_id': job.pk, 'start': start, 'end': start + timedelta(minutes=30)})
    assert error.value.status == 400
    assert not Slot.objects.exists()
