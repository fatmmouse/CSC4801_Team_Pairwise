"""Issue #46: skills edited through the browser profile form must reach matching."""
from django.urls import reverse


def _score(client, job):
    return next(row for row in client.get(reverse('api-jobs')).json()['jobs'] if row['id'] == job.pk)['score']


def test_browser_skills_edit_is_saved_and_changes_match_score(client, people, job):
    candidate = people.bob
    client.force_login(candidate)
    assert _score(client, job) == 50
    response = client.post(reverse('profile', args=[candidate.pk]), {
        'display_name': candidate.display_name,
        'skills_text': 'Python, SQL',
        'resume': candidate.resume,
    })
    assert response.status_code == 302
    candidate.refresh_from_db()
    assert candidate.skills == ['python', 'sql']
    assert _score(client, job) == 100
