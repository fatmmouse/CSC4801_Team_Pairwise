"""Small synchronized PostgreSQL races, not load tests.

SQLite cannot establish PostgreSQL row-locking behavior; these tests explicitly
skip there and must be executed inside the delivered PostgreSQL environment.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import close_old_connections, connection, connections
from django.test import Client
from django.urls import reverse

from recruit.models import Application, Booking, Slot, User

pytestmark = [pytest.mark.postgres, pytest.mark.django_db(transaction=True)]


def postgres_only():
    if connection.vendor != 'postgresql':
        pytest.skip('Requires PostgreSQL: SQLite does not prove row-locking behavior')


def concurrent_bookings(attempts):
    barrier = Barrier(len(attempts))

    def attempt(ids):
        user_id, application_id, slot_id = ids
        close_old_connections()
        try:
            client = Client()
            client.force_login(User.objects.get(pk=user_id))
            barrier.wait(timeout=10)
            response = client.post(reverse('api-book', args=[application_id]), data={'slot_id': slot_id}, content_type='application/json')
            return response.status_code, response.json()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(attempts)) as executor:
        futures = [executor.submit(attempt, ids) for ids in attempts]
        return [future.result(timeout=30) for future in futures]


def test_fp_sched_3_postgres_same_slot_exactly_one_winner(people, job, interviewing, slot):
    postgres_only()
    second = Application.objects.create(candidate=people.bob, job=job, status='Interviewing')
    outcomes = concurrent_bookings([
        (people.alice.pk, interviewing.pk, slot.pk),
        (people.bob.pk, second.pk, slot.pk),
    ])
    assert sorted(status for status, _ in outcomes) == [201, 409]
    loser = next(body for status, body in outcomes if status == 409)
    assert loser == {'error': 'Slot already booked'}
    assert Booking.objects.filter(slot=slot).count() == 1
    assert Booking.objects.count() == 1
    winner = Booking.objects.get()
    assert winner.application_id in {interviewing.pk, second.pk}
    assert Application.objects.filter(status='Interviewing').count() == 2


def test_fp_sched_3_postgres_one_application_cannot_win_two_slots(people, job, interviewing, slot):
    postgres_only()
    other = Slot.objects.create(employer=people.employer, job=job, start=slot.start + timedelta(hours=1), end=slot.end + timedelta(hours=1))
    outcomes = concurrent_bookings([
        (people.alice.pk, interviewing.pk, slot.pk),
        (people.alice.pk, interviewing.pk, other.pk),
    ])
    assert sorted(status for status, _ in outcomes) == [201, 409]
    loser = next(body for status, body in outcomes if status == 409)
    assert loser == {'error': 'Application already has a booking'}
    assert Booking.objects.filter(application=interviewing).count() == 1
    assert Booking.objects.count() == 1
    assert Booking.objects.get().slot_id in {slot.pk, other.pk}
