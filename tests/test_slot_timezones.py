import pytest
from django.urls import reverse

from recruit.models import Slot


def test_fp_sched_1_slot_times_use_shanghai_across_create_list_and_booking(client, people, job, interviewing):
    client.force_login(people.employer)
    slots_url = reverse('api-slots')
    response = client.post(slots_url, {
        'job_id': job.pk, 'start': '2099-03-01T17:00:00Z', 'end': '2099-03-01T17:30:00Z',
    }, content_type='application/json')
    assert response.status_code == 201
    created = response.json()['slot']
    employer_listing = client.get(slots_url).json()['slots'][0]

    client.force_login(people.alice)
    candidate_listing = client.get(slots_url, {'application_id': interviewing.pk}).json()['slots'][0]
    booking = client.post(reverse('api-book', args=[interviewing.pk]), {'slot_id': created['id']},
                          content_type='application/json')
    assert booking.status_code == 201
    for slot in (created, employer_listing, candidate_listing, booking.json()['booking']['slot']):
        assert slot['id'] == created['id']
        assert slot['timezone'] == 'Asia/Shanghai (UTC+08:00)'
        assert slot['start'] == '2099-03-02T01:00:00+08:00'
        assert slot['end'] == '2099-03-02T01:30:00+08:00'


@pytest.mark.parametrize('offset,status', [
    ('+15:59', 201), ('-15:59', 201), ('+16:00', 400), ('-16:00', 400), ('+23:59', 400),
])
def test_fp_sched_1_slot_offsets_respect_database_range(client, people, job, offset, status):
    client.force_login(people.employer)
    response = client.post(reverse('api-slots'), {
        'job_id': job.pk, 'start': f'2099-03-01T09:00:00{offset}', 'end': f'2099-03-01T09:30:00{offset}',
    }, content_type='application/json')
    assert response.status_code == status
    if status == 400:
        assert response.json()['error'] == 'Date is outside the supported timezone range'
        assert not Slot.objects.exists()
    else:
        assert Slot.objects.filter(pk=response.json()['slot']['id']).exists()
