"""Issue #42: the candidate dashboard must render each job's real match score in the HTML."""
import re

from recruit.models import Job


def _rendered_score(html, title):
    card = next(card for card in html.split('<article class="job-card">')[1:] if f'>{title}</a>' in card)
    match = re.search(r'<div class="score-number">(\d+)<small>%</small>', card)
    assert match, f'no rendered score for {title}'
    return int(match.group(1))


def test_dashboard_card_renders_each_jobs_match_score(client, people, job):
    Job.objects.create(employer=people.employer, title='Python Developer',
                       description='Write Python.', required_skills=['Python'])
    Job.objects.create(employer=people.employer, title='Rust Developer',
                       description='Write Rust.', required_skills=['Rust'])
    client.force_login(people.bob)  # bob's skills: ['Python']

    response = client.get('/dashboard/')

    assert response.status_code == 200
    html = response.content.decode()
    assert _rendered_score(html, 'Data Engineer') == 50
    assert _rendered_score(html, 'Python Developer') == 100
    assert _rendered_score(html, 'Rust Developer') == 0
