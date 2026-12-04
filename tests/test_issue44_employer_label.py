"""Issue #44: a candidate's applications list must show the employer of each application."""
import re

from recruit.models import Application, Job


def _employer_label(html, title):
    card = next(card for card in html.split('<article class="application-card">')[1:] if f'>{title}</a>' in card)
    match = re.search(r'<span class="company-label">([^<]+)</span>', card)
    assert match, f'no employer label for {title}'
    return match.group(1)


def test_applications_list_shows_each_employer_company_name(client, people, job, interviewing):
    other_job = Job.objects.create(employer=people.other_employer, title='Analyst',
                                   description='Analyse data.', required_skills=['SQL'])
    Application.objects.create(candidate=people.alice, job=other_job)
    client.force_login(people.alice)

    response = client.get('/applications/')

    assert response.status_code == 200
    html = response.content.decode()
    assert _employer_label(html, 'Data Engineer') == 'North Studio'
    assert _employer_label(html, 'Analyst') == 'South Works'
