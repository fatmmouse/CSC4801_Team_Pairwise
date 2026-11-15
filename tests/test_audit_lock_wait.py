"""A real PostgreSQL lock wait with a controlled clock, using a small fixture."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
import time

import pytest
from django.db import close_old_connections, connection, connections, transaction
from django.utils import timezone

from recruit import services
from recruit.models import Job, Slot, User

pytestmark = [pytest.mark.postgres, pytest.mark.django_db(transaction=True)]


def test_fp_sched_1_postgres_lock_wait_cannot_create_past_availability(people, job, monkeypatch):
    if connection.vendor != 'postgresql':
        pytest.skip('Requires PostgreSQL: verifies an actual waiting database session')
    current = [timezone.now()]
    start = current[0] + timedelta(seconds=1)
    monkeypatch.setattr(services.timezone, 'now', lambda: current[0])
    entered = Event()
    worker_pid = []
    original = services.owned_job

    def observed_job_lookup(*args, **kwargs):
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_backend_pid()')
            worker_pid.append(cursor.fetchone()[0])
        entered.set()
        return original(*args, **kwargs)

    monkeypatch.setattr(services, 'owned_job', observed_job_lookup)

    def create_availability():
        close_old_connections()
        try:
            user = User.objects.get(pk=people.employer.pk)
            try:
                services.create_slot(user, {'job_id': job.pk, 'start': start, 'end': start + timedelta(minutes=30)})
            except services.DomainError as error:
                return error.status
            return 201
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as executor:
        with transaction.atomic():
            Job.objects.select_for_update().get(pk=job.pk)
            future = executor.submit(create_availability)
            assert entered.wait(timeout=5)
            deadline = time.monotonic() + 5
            waiting = False
            while time.monotonic() < deadline:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_stat_clear_snapshot()')
                    cursor.execute('SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s', [worker_pid[0]])
                    row = cursor.fetchone()
                if row and row[0] == 'Lock':
                    waiting = True
                    break
                time.sleep(0.02)
            assert waiting, 'Worker must actually wait for the held job lock'
            current[0] = start + timedelta(seconds=1)
        assert future.result(timeout=10) == 400
    assert not Slot.objects.exists()
