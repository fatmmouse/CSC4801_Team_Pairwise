"""#35: the employer HTML job page must not mix job revisions.

The header skills and each row's score must come from the same read, as the
JSON applicants endpoint already does (#17). A concurrent job edit is simulated
deterministically by committing it between the view's reads.
"""
import re

from django.urls import reverse

from recruit import services
from recruit.models import Application, Job


def test_job_page_header_and_scores_share_one_snapshot(client, people, job, monkeypatch):
    Application.objects.create(candidate=people.alice, job=job)
    original = services.ranked_applicants

    def edit_job_mid_request(employer, job_id):
        # Another request changes the requirements after the page started reading.
        Job.objects.filter(pk=job_id).update(required_skills=['Rust'])
        return original(employer, job_id)

    monkeypatch.setattr(services, 'ranked_applicants', edit_job_mid_request)
    client.force_login(people.employer)
    html = client.get(reverse('job-detail', args=[job.pk])).content.decode()

    header = html.split('<header class="page-head">', 1)[1].split('</header>', 1)[0]
    header_skills = re.findall(r'<span class="skill">([^<]*)</span>', header)
    scores = re.findall(r'<span class="table-score">(\d+)%</span>', html)
    # Alice has Python/SQL: 0% only makes sense next to the new ['Rust'] header,
    # 100% only next to the old ['Python', 'SQL'] header.
    assert (header_skills, scores) in [(['Rust'], ['0']), (['Python', 'SQL'], ['100'])]


def test_job_page_without_applicants_still_renders_job(client, people, job):
    client.force_login(people.employer)
    html = client.get(reverse('job-detail', args=[job.pk])).content.decode()
    assert job.title in html
    assert '<span class="skill">Python</span>' in html.split('<header class="page-head">', 1)[1].split('</header>', 1)[0]
