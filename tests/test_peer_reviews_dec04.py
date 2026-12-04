"""Regression tests for the December 4 peer-review reports (#24–#29)."""
import re
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.urls import reverse

from recruit.models import Job, Slot

User = get_user_model()


def _email(first_domain_char):
    domain = first_domain_char + 'b' * 50 + '.' + 'c' * 60 + '.' + 'd' * 60 + '.test'
    return 'a' * (254 - 1 - len(domain)) + '@' + domain


def _register_payload(username, **overrides):
    payload = {'username': username, 'password': 'Long-pass-2026!x', 'display_name': 'Tester', 'role': 'Candidate'}
    payload.update(overrides)
    return payload


# 24: an email that expands past 254 characters during normalization is a validation error, not a 500.
def test_email_that_grows_during_normalization_is_rejected_by_api(client, db):
    assert len(_email('İ')) == 254
    ascii_response = client.post(reverse('api-register'), _register_payload('asciiuser', email=_email('I')), content_type='application/json')
    assert ascii_response.status_code == 201
    response = client.post(reverse('api-register'), _register_payload('idnuser', email=_email('İ')), content_type='application/json')
    assert response.status_code == 400
    assert 'email' in response.json()['error']
    assert not User.objects.filter(username='idnuser').exists()


def test_email_that_grows_during_normalization_is_rejected_by_browser_form(client, db):
    response = client.post(reverse('register'), _register_payload('idnform', email=_email('İ')))
    assert response.status_code == 400
    assert 'email' in response.content.decode()
    assert not User.objects.filter(username='idnform').exists()


def test_every_stored_email_fits_the_column(client, db):
    client.post(reverse('api-register'), _register_payload('fits', email=_email('I')), content_type='application/json')
    assert all(len(email) <= 254 for email in User.objects.values_list('email', flat=True))


# 25: auth forms must not use UTF-16 maxlength for fields the server counts in code points.
@pytest.mark.parametrize('url_name', ['login', 'register'])
def test_auth_forms_do_not_truncate_supplementary_characters(client, db, url_name):
    html = client.get(reverse(url_name)).content.decode()
    for name in ('username', 'password'):
        tag = re.search(rf'<input[^>]*name="{name}"[^>]*>', html).group(0)
        assert 'maxlength' not in tag, tag


def test_long_supplementary_username_can_sign_in_through_browser_form(client, db):
    username = '\U00020000' * 100
    assert client.post(reverse('api-register'), _register_payload(username), content_type='application/json').status_code == 201
    client.post(reverse('logout'))
    response = client.post(reverse('login'), {'username': username, 'password': 'Long-pass-2026!x'})
    assert response.status_code == 302


# 26: the HTML availability form applies the same offset validation as the API (#19).
@pytest.mark.parametrize('offset', ['+00:99', '-00:99', '+00:01:99', '+08:00:00.5'])
def test_html_slot_form_rejects_invalid_offsets(client, people, job, offset):
    client.force_login(people.employer)
    response = client.post(reverse('slots'), {
        'job': job.pk, 'start': '2031-04-01T10:00' + offset, 'end': '2031-04-01T10:30' + offset,
    })
    assert response.status_code == 400
    assert not Slot.objects.exists()


@pytest.mark.parametrize('suffix', ['', '+08:00', 'Z'])
def test_html_slot_form_still_accepts_valid_times(client, people, job, suffix):
    client.force_login(people.employer)
    response = client.post(reverse('slots'), {
        'job': job.pk, 'start': '2031-04-01T10:00' + suffix, 'end': '2031-04-01T10:30' + suffix,
    })
    assert response.status_code == 302
    assert Slot.objects.count() == 1


# 27: single-line fields reject line breaks, so the one-line browser inputs can round-trip them.
@pytest.mark.parametrize('title', ['Senior\nEngineer', 'Senior\r\nEngineer', 'Senior\rEngineer'])
def test_job_title_with_line_break_is_rejected(client, people, job, title):
    client.force_login(people.employer)
    created = client.post(reverse('api-jobs'), {'title': title, 'description': 'd', 'required_skills': []}, content_type='application/json')
    assert created.status_code == 400
    updated = client.post(reverse('api-job', args=[job.pk]), {'title': title, 'description': 'd', 'required_skills': []}, content_type='application/json')
    assert updated.status_code == 400
    job.refresh_from_db()
    assert job.title == 'Data Engineer'


def test_single_line_profile_fields_reject_line_breaks(client, people):
    client.force_login(people.employer)
    response = client.post(reverse('api-company'), {'company_name': 'North\nStudio', 'company_description': 'x'}, content_type='application/json')
    assert response.status_code == 400
    response = client.post(reverse('api-register'), _register_payload('linebreak', display_name='Two\nLines'), content_type='application/json')
    assert response.status_code == 400


def test_browser_edit_keeps_existing_title(client, people, job):
    client.force_login(people.employer)
    response = client.post(reverse('job-edit', args=[job.pk]), {'title': job.title, 'description': 'Changed description only.', 'skills_text': 'Python, SQL'})
    assert response.status_code == 302
    job.refresh_from_db()
    assert job.title == 'Data Engineer' and job.description == 'Changed description only.'


# 28: a password that the single-line browser login cannot reproduce is refused at registration.
@pytest.mark.parametrize('password', ['Business\nDemo2026!', 'Business\r\nDemo2026!', 'Business\rDemo2026!'])
def test_password_with_line_break_is_rejected(client, db, password):
    response = client.post(reverse('api-register'), _register_payload('lfpass', password=password), content_type='application/json')
    assert response.status_code == 400
    assert not User.objects.filter(username='lfpass').exists()


# 29: a long company name wraps inside its card instead of pushing every match score off-screen.
def test_job_card_text_column_can_shrink_and_company_label_wraps():
    css = (Path(settings.BASE_DIR) / 'recruit/static/recruit/site.css').read_text()
    assert re.search(r'\.job-card>div:first-child\{[^}]*min-width:0', css)
    assert re.search(r'\.workspace>section\{[^}]*min-width:0', css)
    assert re.search(r'\.company-label\{[^}]*overflow-wrap:anywhere', css)
