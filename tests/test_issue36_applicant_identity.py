"""#36: same-name applicants must be distinguishable on the employer job page."""
from django.urls import reverse

from recruit.models import Application


def test_same_name_applicants_show_username_and_detail_link(client, people, job):
    people.alice.display_name = 'Alex Chen'
    people.alice.save(update_fields=['display_name'])
    people.bob.display_name = 'Alex Chen'
    people.bob.save(update_fields=['display_name'])
    first = Application.objects.create(candidate=people.alice, job=job)
    second = Application.objects.create(candidate=people.bob, job=job)

    client.force_login(people.employer)
    html = client.get(reverse('job-detail', args=[job.pk])).content.decode()

    assert '@alice' in html and '@bob' in html
    for application in (first, second):
        assert f'href="{reverse("application-detail", args=[application.pk])}"' in html


def test_application_detail_link_is_usable_by_owner(client, people, job):
    application = Application.objects.create(candidate=people.alice, job=job)
    client.force_login(people.employer)
    response = client.get(reverse('application-detail', args=[application.pk]))
    assert response.status_code == 200
    assert 'alice' in response.content.decode()
