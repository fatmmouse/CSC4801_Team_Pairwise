import pytest
from django.urls import reverse

from recruit import services


def displayed_skills(client, url):
    return client.get(url).context['form']['skills_text'].value()


def test_editing_job_title_preserves_comma_skill_and_score(client, people):
    client.force_login(people.employer)
    created = client.post(reverse('api-jobs'), {
        'title': 'Original', 'description': 'Example', 'required_skills': ['SQL, advanced'],
    }, content_type='application/json')
    assert created.status_code == 201
    key = created.json()['job']['id']
    url = reverse('job-edit', args=[key])
    edited = client.post(url, {
        'title': 'New title', 'description': 'Example', 'skills_text': displayed_skills(client, url),
    })
    assert edited.status_code == 302
    client.force_login(people.alice)
    result = next(row for row in client.get(reverse('api-jobs')).json()['jobs'] if row['id'] == key)
    assert result['title'] == 'New title'
    assert result['required_skills'] == ['sql, advanced']
    assert result['score'] == 0


def test_editing_saved_skill_with_expanding_lowercase(client, people):
    original = 'İ' + 'x' * 99
    client.force_login(people.employer)
    job = services.create_job(people.employer, {
        'title': 'Original', 'description': 'Example', 'required_skills': [original],
    })
    assert job.required_skills == [original.lower()]
    url = reverse('job-edit', args=[job.pk])
    response = client.post(url, {
        'title': 'Edited', 'description': job.description, 'skills_text': displayed_skills(client, url),
    })
    assert response.status_code == 302
    job.refresh_from_db()
    assert job.title == 'Edited'
    assert job.required_skills == [original.lower()]
    with pytest.raises(services.DomainError):
        services.update_job(people.employer, job.pk, {
            'title': 'Edited', 'description': job.description, 'required_skills': ['x' * 101],
        })


def test_maximum_candidate_skills_survive_display_name_edit(client, people):
    client.force_login(people.alice)
    skills = [f'{i:02d}' + 'x' * 98 for i in range(100)]
    services.update_candidate(people.alice, people.alice.pk, {
        'display_name': 'Before', 'skills': skills, 'resume': '',
    })
    url = reverse('profile', args=[people.alice.pk])
    response = client.post(url, {
        'display_name': 'After', 'skills_text': displayed_skills(client, url), 'resume': '',
    })
    assert response.status_code == 302
    people.alice.refresh_from_db()
    assert people.alice.display_name == 'After'
    assert people.alice.skills == skills


@pytest.mark.parametrize('resume', ['a' * 49998 + '\n\n', 'leading\r\nline\rseparator\n'])
def test_profile_edit_preserves_original_resume_line_endings(client, people, resume):
    client.force_login(people.alice)
    services.update_candidate(people.alice, people.alice.pk, {
        'display_name': 'Before', 'skills': [], 'resume': resume,
    })
    url = reverse('profile', args=[people.alice.pk])
    textarea_value = client.get(url).context['form']['resume'].value()
    browser_payload = textarea_value.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\r\n')
    response = client.post(url, {'display_name': 'After', 'skills_text': '', 'resume': browser_payload})
    assert response.status_code == 302
    people.alice.refresh_from_db()
    assert people.alice.display_name == 'After'
    assert people.alice.resume == resume


def test_supplementary_unicode_titles_use_character_limit(client, people):
    client.force_login(people.employer)
    url = reverse('job-create')
    field = client.get(url).context['form']['title']
    # Browsers interpret native maxlength as UTF-16 code units.
    assert 'maxlength=' not in field.as_widget()
    title = '😀' * 180
    assert client.post(url, {'title': title, 'description': 'Example', 'skills_text': ''}).status_code == 302
    assert people.employer.jobs.get(title=title)
    response = client.post(url, {'title': title + 'a', 'description': 'Example', 'skills_text': ''})
    assert response.context['form'].has_error('title', 'max_length')
