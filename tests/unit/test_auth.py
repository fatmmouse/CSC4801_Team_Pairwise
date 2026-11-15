import pytest
from django.contrib.auth.hashers import check_password, identify_hasher
from django.contrib.auth.models import AnonymousUser

from recruit import services
from recruit.models import User


pytestmark = pytest.mark.django_db


def registration(**overrides):
    data = {
        'username': 'new_candidate',
        'email': 'new@example.test',
        'password': 'Strong-Local-Only-5921!',
        'role': 'Candidate',
        'display_name': 'New Candidate',
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize('role', ['Candidate', 'Employer'])
def test_fp_auth_1_registration_supports_exact_application_roles(role):
    user = services.register_user(registration(role=role))
    assert user.pk is not None
    assert user.role == role
    assert User.objects.get(pk=user.pk).username == 'new_candidate'


def test_fp_auth_1_duplicate_identifier_is_rejected_without_extra_user():
    services.register_user(registration())
    before = User.objects.count()
    with pytest.raises(services.DomainError):
        services.register_user(registration(email='another@example.test'))
    assert User.objects.count() == before


@pytest.mark.parametrize('role', ['Admin', 'candidate', '', 'Owner'])
def test_fp_auth_1_invalid_role_is_rejected(role):
    with pytest.raises(services.DomainError):
        services.register_user(registration(role=role))
    assert not User.objects.exists()


def test_fp_auth_2_password_is_salted_and_verifiable():
    first = services.register_user(registration())
    second = services.register_user(registration(username='second', email='second@example.test'))
    password = registration()['password']
    assert first.password != password
    assert first.password != second.password
    assert identify_hasher(first.password).algorithm in {'pbkdf2_sha256', 'pbkdf2_sha1', 'argon2', 'bcrypt_sha256', 'scrypt'}
    assert check_password(password, first.password)
    assert not check_password('wrong-password', first.password)


def test_fp_auth_3_service_distinguishes_unauthenticated_forbidden_and_missing(people, job):
    for user, job_id, expected in [
        (AnonymousUser(), job.pk, 401),
        (people.alice, job.pk, 403),
        (people.other_employer, job.pk, 403),
        (people.employer, 999999, 404),
    ]:
        with pytest.raises(services.DomainError) as error:
            services.update_job(user, job_id, {'title': 'Changed', 'description': 'Text', 'required_skills': []})
        assert error.value.status == expected
    job.refresh_from_db()
    assert job.title == 'Data Engineer'


@pytest.mark.parametrize('changes', [
    {'username': ''}, {'username': ' '}, {'username': 'bad space'},
    {'display_name': ''}, {'password': 'short'}, {'password': None},
    {'email': 'invalid-email'},
])
def test_fp_auth_1_invalid_registration_does_not_create_account(changes):
    with pytest.raises(services.DomainError) as error:
        services.register_user(registration(**changes))
    assert error.value.status == 400
    assert not User.objects.exists()
