"""Scheduling endpoints must never coerce a malformed identifier to a real row."""
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from recruit.models import Booking, Slot


@pytest.mark.parametrize('kind', ['fraction', 'boolean', 'underscore', 'whitespace', 'unicode', 'null', 'missing'])
def test_booking_rejects_malformed_slot_id_without_creating_booking(client, people, interviewing, slot, kind):
    client.force_login(people.alice)
    invalid = {
        'fraction': slot.pk + 0.5,
        'boolean': True,
        'underscore': f'0_{slot.pk}',
        'whitespace': f' {slot.pk} ',
        'unicode': str(slot.pk).translate(str.maketrans('0123456789', '０１２３４５６７８９')),
        'null': None,
    }
    body = {'slot_id': invalid[kind]} if kind != 'missing' else {}
    response = client.post(reverse('api-book', args=[interviewing.pk]), body, content_type='application/json')
    assert response.status_code == 400
    assert not Booking.objects.exists()


def test_slot_creation_rejects_fractional_job_id_without_creating_slot(client, people, job):
    client.force_login(people.employer)
    start = timezone.now() + timedelta(days=2)
    response = client.post(reverse('api-slots'), {
        'job_id': job.pk + 0.5,
        'start': start.isoformat(),
        'end': (start + timedelta(minutes=30)).isoformat(),
    }, content_type='application/json')
    assert response.status_code == 400
    assert not Slot.objects.exists()


def test_slot_listing_rejects_non_decimal_application_id(client, people, interviewing):
    client.force_login(people.alice)
    response = client.get(reverse('api-slots'), {'application_id': f'0_{interviewing.pk}'})
    assert response.status_code == 400


def test_decimal_strings_still_identify_the_requested_slot(client, people, interviewing, slot):
    client.force_login(people.alice)
    listing = client.get(reverse('api-slots'), {'application_id': str(interviewing.pk)})
    assert listing.status_code == 200
    assert [record['id'] for record in listing.json()['slots']] == [slot.pk]
    result = client.post(reverse('api-book', args=[interviewing.pk]), {'slot_id': str(slot.pk)}, content_type='application/json')
    assert result.status_code == 201
    assert Booking.objects.get(application=interviewing).slot_id == slot.pk
