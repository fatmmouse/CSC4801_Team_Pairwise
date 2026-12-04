"""Issue #47: the employer's browser delete form must remove that specific slot."""
from datetime import timedelta

from django.urls import reverse

from recruit.models import Slot


def test_browser_slot_delete_removes_only_that_slot(client, people, job, slot):
    other = Slot.objects.create(
        employer=people.employer, job=job,
        start=slot.start + timedelta(hours=2), end=slot.end + timedelta(hours=2),
    )
    client.force_login(people.employer)
    response = client.post(reverse('slot-delete', args=[slot.pk]))
    assert response.status_code == 302
    assert response.url == reverse('slots')
    assert not Slot.objects.filter(pk=slot.pk).exists()
    assert Slot.objects.filter(pk=other.pk).exists()
