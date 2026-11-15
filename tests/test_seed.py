from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from recruit import services
from recruit.models import Application, Booking, Job, Slot, User

pytestmark = pytest.mark.django_db(transaction=True)


def demo_snapshot():
    return {
        'users': list(User.objects.order_by('pk').values_list('pk', 'username', 'role', 'skills', 'resume')),
        'jobs': list(Job.objects.order_by('pk').values_list('pk', 'employer_id', 'title', 'description', 'required_skills')),
        'applications': list(Application.objects.order_by('pk').values_list('pk', 'candidate_id', 'job_id', 'status')),
        'slots': list(Slot.objects.order_by('pk').values_list('pk', 'employer_id', 'job_id', 'start', 'end')),
    }


def test_fp_doc_3_seed_is_resettable_and_contains_all_required_scenarios():
    call_command('seed_demo', reset=True, base_date='2099-03-01', stdout=StringIO())
    assert User.objects.filter(role='Candidate').count() >= 2
    assert User.objects.filter(role='Employer').count() >= 2
    assert Job.objects.count() >= 2
    assert set(Application.objects.values_list('status', flat=True)) == {'Pending', 'Interviewing', 'Rejected', 'Accepted'}
    candidates = {user.username: user for user in User.objects.filter(role='Candidate')}
    target = Job.objects.get(title='Data Engineer')
    assert services.match_score(candidates['alice'].skills, target.required_skills) == 100
    assert services.match_score(candidates['bob'].skills, target.required_skills) == 50
    assert services.match_score(candidates['robin'].skills, target.required_skills) == 0
    empty = Job.objects.get(title='Open Application')
    assert services.match_score(candidates['robin'].skills, empty.required_skills) == 100
    eligible = list(Application.objects.filter(job=target, status='Interviewing'))
    assert len(eligible) >= 2
    assert all(not Booking.objects.filter(application=application).exists() for application in eligible)
    common_slots = [set(services.available_slots(application).values_list('pk', flat=True)) for application in eligible]
    assert set.intersection(*common_slots)
    assert all(slot.end - slot.start == timedelta(minutes=30) and slot.start > timezone.now() for slot in Slot.objects.all())
    first = demo_snapshot()
    with pytest.raises(CommandError):
        call_command('seed_demo', base_date='2099-03-01', stdout=StringIO())
    assert demo_snapshot() == first
    call_command('seed_demo', reset=True, base_date='2099-03-01', stdout=StringIO())
    assert demo_snapshot() == first
