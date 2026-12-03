from datetime import datetime, timedelta

import pytest
from django.urls import reverse

from recruit.models import Booking, Slot


@pytest.mark.parametrize('offset', [
    '+00:99', '-00:99', '+00:01:99',
    '+08:00:00.5', '+08:00:30.5', '+08:00:00.000001', '+00:00:00.5',
])
def test_invalid_offset_returns_validation_error_without_creating_slot(client, people, job, offset):
    client.force_login(people.employer)
    response = client.post(reverse('api-slots'), {
        'job_id': job.pk,
        'start': '2031-04-01T09:00:00' + offset,
        'end': '2031-04-01T09:30:00' + offset,
    }, content_type='application/json')
    assert response.status_code == 400
    assert response.json()['error']
    assert not Slot.objects.exists()


@pytest.mark.parametrize(('timestamp', 'interval'), [
    ('2031-12-31T23:45:00+08:00', '23:45–1 Jan 2032 00:15'),
    ('2031-04-01T09:00:55+08:00', '09:00:55–09:30:55'),
    ('2031-04-01T09:00:00.123456+08:00', '09:00:00.123456–09:30:00.123456'),
])
def test_browser_displays_exact_slot_interval_before_and_after_booking(
        client, people, job, interviewing, timestamp, interval):
    start = datetime.fromisoformat(timestamp)
    slot = Slot.objects.create(employer=people.employer, job=job, start=start, end=start + timedelta(minutes=30))
    client.force_login(people.employer)
    assert interval in client.get(reverse('slots')).content.decode()

    application_url = reverse('application-detail', args=[interviewing.pk])
    client.force_login(people.alice)
    assert interval in client.get(application_url).content.decode()
    Booking.objects.create(application=interviewing, slot=slot)
    assert interval in client.get(application_url).content.decode()
    assert interval in client.get(reverse('applications')).content.decode()
    client.force_login(people.employer)
    assert interval in client.get(application_url).content.decode()
    assert interval in client.get(reverse('job-detail', args=[job.pk])).content.decode()
