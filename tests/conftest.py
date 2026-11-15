from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.utils import timezone

from recruit.models import Application, Job, Slot


@pytest.fixture(scope='session')
def fixture_password_hash():
    # Fixture accounts share a synthetic credential; the hashing contract itself
    # is tested with independently generated credentials in test_auth.py.
    return make_password('Local-Test-Only-7831!')


@pytest.fixture
def people(db, fixture_password_hash):
    user_model = get_user_model()

    def make(username, role, **fields):
        return user_model.objects.create(
            username=username,
            email=f'{username}@example.test',
            password=fixture_password_hash,
            role=role,
            display_name=fields.pop('display_name', username),
            **fields,
        )

    return SimpleNamespace(
        alice=make('alice', 'Candidate', skills=['Python', 'SQL'], resume='Alice private resume'),
        bob=make('bob', 'Candidate', skills=['Python'], resume='Bob private resume'),
        employer=make('north', 'Employer', company_name='North Studio', company_description='Local demo company'),
        other_employer=make('south', 'Employer', company_name='South Works', company_description='Other local company'),
    )


@pytest.fixture
def job(people):
    return Job.objects.create(
        employer=people.employer,
        title='Data Engineer',
        description='Build useful data systems.',
        required_skills=['Python', 'SQL'],
    )


@pytest.fixture
def interviewing(people, job):
    return Application.objects.create(candidate=people.alice, job=job, status='Interviewing')


@pytest.fixture
def slot(people, job):
    start = timezone.now() + timedelta(days=2)
    return Slot.objects.create(
        employer=people.employer, job=job, start=start, end=start + timedelta(minutes=30)
    )
