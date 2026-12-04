"""#27: single-line values stored before line breaks were rejected must round-trip too."""
import importlib
import re

import pytest
from django.apps import apps
from django.db.migrations.recorder import MigrationRecorder
from django.urls import reverse

from recruit.models import Job, User

migration = importlib.import_module('recruit.migrations.0002_single_line_fields')


def _title_input(html):
    tag = re.search(r'<input[^>]*name="title"[^>]*>', html).group(0)
    return re.search(r'value="([^"]*)"', tag).group(1)


@pytest.mark.django_db
def test_migration_is_applied_to_the_database():
    assert MigrationRecorder.Migration.objects.filter(app='recruit', name='0002_single_line_fields').exists()


@pytest.mark.django_db
def test_stored_multiline_title_survives_description_only_browser_edit(client, people):
    job = Job.objects.create(employer=people.employer, title='Placeholder', description='Normal description.', required_skills=[])
    # Simulate a row written by the API before line breaks were rejected.
    Job.objects.filter(pk=job.pk).update(title='Senior\nEngineer')

    migration.normalize_single_line_fields(apps, None)
    job.refresh_from_db()
    assert job.title == 'Senior Engineer'

    client.force_login(people.employer)
    html = client.get(reverse('job-edit', args=[job.pk])).content.decode()
    shown = _title_input(html)
    assert shown == 'Senior Engineer'
    response = client.post(reverse('job-edit', args=[job.pk]), {'title': shown, 'description': 'Changed description only.', 'skills_text': ''})
    assert response.status_code == 302
    job.refresh_from_db()
    assert (job.title, job.description) == ('Senior Engineer', 'Changed description only.')


@pytest.mark.django_db
def test_migration_policy_for_names_and_untouched_values(people):
    User.objects.filter(pk=people.employer.pk).update(display_name='Ada\r\n\r\nLovelace', company_name='\nNorth\rStudio\n')
    clean = Job.objects.create(employer=people.employer, title='  Data  Engineer ', description='d', required_skills=[])

    migration.normalize_single_line_fields(apps, None)
    people.employer.refresh_from_db()
    clean.refresh_from_db()
    assert people.employer.display_name == 'Ada Lovelace'
    assert people.employer.company_name == 'North Studio'
    assert clean.title == '  Data  Engineer '
