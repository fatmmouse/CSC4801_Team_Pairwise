from datetime import timedelta

import pytest
from django.utils import timezone

from recruit import services
from recruit.models import Application, Booking, Job, Slot


pytestmark = pytest.mark.django_db


def rejected(status, operation, *args):
    with pytest.raises(services.DomainError) as error:
        operation(*args)
    assert error.value.status == status
    return error.value


def test_fp_sched_1_slot_creation_timezones_and_deletion(people, job):
    start = timezone.now() + timedelta(days=3)
    slot = services.create_slot(people.employer, {'job_id': job.pk, 'start': start, 'end': start + timedelta(minutes=30)})
    assert slot.employer_id == people.employer.pk
    assert slot.start == start
    assert slot.end - slot.start == timedelta(minutes=30)
    assert timezone.is_aware(slot.start)
    rejected(403, services.delete_slot, people.other_employer, slot.pk)
    services.delete_slot(people.employer, slot.pk)
    assert not Slot.objects.filter(pk=slot.pk).exists()


@pytest.mark.parametrize('offset,duration', [(2, 0), (2, 29), (2, 31), (2, -30), (-2, 30)])
def test_fp_sched_1_invalid_slots(people, job, offset, duration):
    start = timezone.now() + timedelta(days=offset)
    rejected(400, services.create_slot, people.employer, {'job_id': job.pk, 'start': start, 'end': start + timedelta(minutes=duration)})
    assert not Slot.objects.exists()


def test_fp_sched_1_rejects_wrong_role_owner_and_preserves_explicit_timezone(people, job):
    start = timezone.now() + timedelta(days=3)
    data = {'job_id': job.pk, 'start': start, 'end': start + timedelta(minutes=30)}
    rejected(403, services.create_slot, people.alice, data)
    rejected(403, services.create_slot, people.other_employer, data)
    # An explicit API timezone offset must not be silently reinterpreted.
    explicit = services.create_slot(people.employer, {
        'job_id': job.pk, 'start': '2030-03-01T10:00:00+08:00', 'end': '2030-03-01T10:30:00+08:00',
    })
    assert explicit.start.utcoffset() is not None
    assert explicit.start.astimezone(timezone.get_fixed_timezone(480)).hour == 10


def test_fp_sched_2_eligible_booking(people, interviewing, slot):
    booking = services.book_slot(people.alice, interviewing.pk, slot.pk)
    assert booking.application_id == interviewing.pk
    assert booking.slot_id == slot.pk
    assert Booking.objects.count() == 1
    rejected(409, services.delete_slot, people.employer, slot.pk)
    services.set_application_status(people.employer, interviewing.pk, 'Accepted')
    assert Booking.objects.get(pk=booking.pk).slot_id == slot.pk
    rejected(409, services.delete_slot, people.employer, slot.pk)


def test_fp_sched_2_same_employer_different_job_is_eligible(people, interviewing, slot):
    other_job = Job.objects.create(employer=people.employer, title='Other role', description='Other role', required_skills=[])
    slot.job = other_job
    slot.save()
    booking = services.book_slot(people.alice, interviewing.pk, slot.pk)
    assert booking.application_id == interviewing.pk


@pytest.mark.parametrize('status', ['Pending', 'Rejected', 'Accepted'])
def test_fp_sched_2_ineligible_status_cannot_partially_book(people, interviewing, slot, status):
    interviewing.status = status
    interviewing.save()
    rejected(409, services.book_slot, people.alice, interviewing.pk, slot.pk)
    assert not Booking.objects.exists()
    interviewing.refresh_from_db()
    assert interviewing.status == status


def test_fp_sched_2_ineligible_owner_employer_and_past_slot(people, interviewing, slot):
    rejected(403, services.book_slot, people.bob, interviewing.pk, slot.pk)
    rejected(403, services.book_slot, people.employer, interviewing.pk, slot.pk)
    assert not Booking.objects.exists()
    foreign = Job.objects.create(employer=people.other_employer, title='Foreign', description='Foreign', required_skills=[])
    slot.employer = people.other_employer
    slot.job = foreign
    slot.save()
    rejected(403, services.book_slot, people.alice, interviewing.pk, slot.pk)
    assert not Booking.objects.exists()
    slot.employer = people.employer
    slot.job = interviewing.job
    slot.start = timezone.now() - timedelta(days=1)
    slot.end = slot.start + timedelta(minutes=30)
    slot.save()
    rejected(409, services.book_slot, people.alice, interviewing.pk, slot.pk)
    assert not Booking.objects.exists()


def test_fp_sched_3_conflict_contract(people, job, interviewing, slot):
    services.book_slot(people.alice, interviewing.pk, slot.pk)
    second = Application.objects.create(candidate=people.bob, job=job, status='Interviewing')
    error = rejected(409, services.book_slot, people.bob, second.pk, slot.pk)
    assert error.message == 'Slot already booked'
    assert Booking.objects.filter(slot=slot).count() == 1
    assert not Booking.objects.filter(application=second).exists()


def test_fp_sched_2_application_cannot_book_a_second_slot(people, job, interviewing, slot):
    services.book_slot(people.alice, interviewing.pk, slot.pk)
    later = Slot.objects.create(employer=people.employer, job=job, start=slot.start + timedelta(hours=1), end=slot.end + timedelta(hours=1))
    rejected(409, services.book_slot, people.alice, interviewing.pk, later.pk)
    assert Booking.objects.filter(application=interviewing).count() == 1
    assert not Booking.objects.filter(slot=later).exists()


@pytest.mark.parametrize('start,end', [
    ('2099-03-01T10:00:00', '2099-03-01T10:30:00'),
    ('invalid', '2099-03-01T10:30:00+08:00'),
    ('2099-03-01T10:00:00+08:00', None),
])
def test_fp_sched_1_naive_and_malformed_api_time_is_rejected(people, job, start, end):
    rejected(400, services.create_slot, people.employer, {'job_id': job.pk, 'start': start, 'end': end})
    assert not Slot.objects.exists()


def test_fp_sched_2_missing_records_are_404_and_do_not_create_booking(people, interviewing, slot):
    rejected(404, services.book_slot, people.alice, 999999, slot.pk)
    rejected(404, services.book_slot, people.alice, interviewing.pk, 999999)
    assert not Booking.objects.exists()


def test_fp_sched_1_availability_excludes_booked_past_and_foreign_slots(people, job, interviewing, slot):
    later = Slot.objects.create(employer=people.employer, job=job, start=slot.start + timedelta(hours=1), end=slot.end + timedelta(hours=1))
    past = Slot.objects.create(employer=people.employer, job=job, start=timezone.now() - timedelta(days=1), end=timezone.now() - timedelta(days=1) + timedelta(minutes=30))
    foreign_job = Job.objects.create(employer=people.other_employer, title='Foreign', description='Foreign', required_skills=[])
    foreign = Slot.objects.create(employer=people.other_employer, job=foreign_job, start=slot.start, end=slot.end)
    services.book_slot(people.alice, interviewing.pk, slot.pk)
    assert list(services.available_slots(interviewing).values_list('pk', flat=True)) == [later.pk]
    assert {slot.pk, past.pk, foreign.pk}.isdisjoint(services.available_slots(interviewing).values_list('pk', flat=True))
