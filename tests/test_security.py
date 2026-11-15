"""Security evidence against the actual data access and rendered pages."""
import pytest
from django.db import connection
from django.urls import reverse
from django.utils.html import escape

from recruit import services
from recruit.models import Application, Job

pytestmark = pytest.mark.django_db


def test_fp_sec_2_sql_metacharacters_remain_bound_values(people):
    payload = "Analyst'); DROP TABLE recruit_job; --"
    calls = []

    def observe(execute, sql, params, many, context):
        calls.append((sql, params))
        return execute(sql, params, many, context)

    with connection.execute_wrapper(observe):
        row = services.create_job(people.employer, {'title': payload, 'description': 'A safe literal value', 'required_skills': []})
    insertion = [(sql, params) for sql, params in calls if sql.lstrip().upper().startswith('INSERT')]
    assert insertion
    assert any(payload in params for _, params in insertion)
    assert all(payload not in sql for sql, _ in insertion)
    assert Job.objects.get(pk=row.pk).title == payload
    assert services.ranked_jobs(people.alice)[0].pk == row.pk
    # The same value can be edited and removed normally: no executable SQL ran.
    services.update_job(people.employer, row.pk, {'title': payload, 'description': 'Still a literal', 'required_skills': []})
    services.delete_job(people.employer, row.pk)
    assert Job.objects.count() == 0


def test_fp_sec_2_identifier_injection_does_not_bypass_object_access(client, people, job):
    client.force_login(people.other_employer)
    response = client.get(f'/api/jobs/{job.pk}%20OR%201=1/')
    assert response.status_code == 404
    assert Job.objects.count() == 1


@pytest.mark.parametrize('field,role,page', [
    ('display_name', 'candidate', 'profile'),
    ('resume', 'candidate', 'profile'),
    ('skills', 'candidate', 'dashboard'),
    ('company_name', 'employer', 'company'),
    ('company_description', 'employer', 'company'),
    ('title', 'job', 'job-detail'),
    ('description', 'job', 'job-detail'),
    ('required_skills', 'job', 'job-detail'),
])
def test_fp_sec_3_all_user_content_is_escaped_in_real_html(client, people, job, field, role, page):
    payload = '<script>alert(1)</script>'
    if role == 'candidate':
        user = people.alice
        setattr(user, field, [payload] if field == 'skills' else payload)
        user.save()
    elif role == 'employer':
        user = people.employer
        setattr(user, field, payload)
        user.save()
    else:
        user = people.alice
        setattr(job, field, [payload] if field == 'required_skills' else payload)
        job.save()
    client.force_login(user)
    args = [user.pk] if page == 'profile' else [job.pk] if page == 'job-detail' else []
    response = client.get(reverse(page, args=args))
    assert response.status_code == 200
    assert payload.encode() not in response.content
    assert str(escape(payload)).encode() in response.content


def test_fp_sec_3_applicant_identity_and_skills_are_escaped_and_resume_is_absent(client, people, job):
    payload = '<script>alert(1)</script>'
    people.alice.display_name = payload
    people.alice.skills = [payload]
    people.alice.resume = 'DO-NOT-LEAK-RESUME'
    people.alice.save()
    Application.objects.create(candidate=people.alice, job=job)
    client.force_login(people.employer)
    response = client.get(reverse('job-detail', args=[job.pk]))
    assert response.status_code == 200
    assert payload.encode() not in response.content
    assert str(escape(payload)).encode() in response.content
    assert b'DO-NOT-LEAK-RESUME' not in response.content


def test_fp_sec_4_database_is_an_isolated_test_database():
    name = str(connection.settings_dict['NAME'])
    assert name.startswith('test_') or ':memory:' in name or 'mode=memory' in name
    assert connection.settings_dict['NAME'] != 'recruit'


@pytest.mark.parametrize('field', ['username', 'display_name', 'email'])
def test_registration_rejects_nul_text_without_creating_user(client, field):
    payload = {'username': 'new-account', 'display_name': 'New Account', 'email': 'new@example.test', 'password': 'Local-Only-9843!', 'role': 'Candidate'}
    payload[field] = 'bad\x00value'
    response = client.post(reverse('api-register'), data=payload, content_type='application/json')
    assert response.status_code == 400
    from recruit.models import User
    assert not User.objects.exists()


@pytest.mark.parametrize('field', ['display_name', 'resume', 'skills'])
def test_candidate_rejects_nul_text_before_database_write(client, people, field):
    before = (people.alice.display_name, people.alice.resume, people.alice.skills)
    payload = {'display_name': 'New Name', 'resume': 'New Resume', 'skills': ['Python']}
    payload[field] = ['bad\x00skill'] if field == 'skills' else 'bad\x00text'
    client.force_login(people.alice)
    response = client.post(reverse('api-candidate', args=[people.alice.pk]), data=payload, content_type='application/json')
    assert response.status_code == 400
    people.alice.refresh_from_db()
    assert (people.alice.display_name, people.alice.resume, people.alice.skills) == before


@pytest.mark.parametrize('field', ['company_name', 'company_description'])
def test_company_rejects_nul_text_before_database_write(client, people, field):
    before = (people.employer.company_name, people.employer.company_description)
    payload = {'company_name': 'New Company', 'company_description': 'New Description'}
    payload[field] = 'bad\x00text'
    client.force_login(people.employer)
    response = client.post(reverse('api-company'), data=payload, content_type='application/json')
    assert response.status_code == 400
    people.employer.refresh_from_db()
    assert (people.employer.company_name, people.employer.company_description) == before


@pytest.mark.parametrize('field', ['title', 'description', 'required_skills'])
def test_job_rejects_nul_text_before_database_write(client, people, job, field):
    before = (job.title, job.description, job.required_skills)
    payload = {'title': 'New Role', 'description': 'New Description', 'required_skills': ['Python']}
    payload[field] = ['bad\x00skill'] if field == 'required_skills' else 'bad\x00text'
    client.force_login(people.employer)
    created = client.post(reverse('api-jobs'), data=payload, content_type='application/json')
    assert created.status_code == 400
    updated = client.post(reverse('api-job', args=[job.pk]), data=payload, content_type='application/json')
    assert updated.status_code == 400
    assert Job.objects.count() == 1
    job.refresh_from_db()
    assert (job.title, job.description, job.required_skills) == before


@pytest.mark.parametrize('field', ['username', 'password'])
@pytest.mark.parametrize('unsupported', ['bad\x00value', 'bad\ud800value'])
def test_login_rejects_database_unsupported_text_as_validation_error(client, field, unsupported):
    payload = {'username': 'no-such-user', 'password': 'Local-Only-9843!'}
    payload[field] = unsupported
    response = client.post(reverse('api-login'), data=payload, content_type='application/json')
    assert response.status_code == 400


@pytest.mark.parametrize('field', ['username', 'display_name', 'email', 'password'])
def test_registration_rejects_unpaired_unicode_surrogate(client, field):
    payload = {'username': 'new-account', 'display_name': 'New Account', 'email': 'new@example.test', 'password': 'Local-Only-9843!', 'role': 'Candidate'}
    payload[field] = 'bad\ud800value'
    response = client.post(reverse('api-register'), data=payload, content_type='application/json')
    assert response.status_code == 400
    from recruit.models import User
    assert not User.objects.exists()


@pytest.mark.parametrize('field', ['display_name', 'resume', 'skills'])
def test_profile_rejects_unpaired_unicode_surrogate_without_mutation(client, people, field):
    before = (people.alice.display_name, people.alice.resume, people.alice.skills)
    payload = {'display_name': 'New Name', 'resume': 'New Resume', 'skills': ['Python']}
    payload[field] = ['bad\ud800skill'] if field == 'skills' else 'bad\ud800text'
    client.force_login(people.alice)
    response = client.post(reverse('api-candidate', args=[people.alice.pk]), data=payload, content_type='application/json')
    assert response.status_code == 400
    people.alice.refresh_from_db()
    assert (people.alice.display_name, people.alice.resume, people.alice.skills) == before
