"""Access-policy and ranking regressions from the December peer review."""

from types import SimpleNamespace

import pytest
from django.urls import reverse

from recruit import services, views
from recruit.models import Application, Booking, Job, Slot


def test_slot_form_and_service_check_job_owner_before_time_fields(client, people, job, monkeypatch):
    client.force_login(people.other_employer)
    response = client.post(reverse('slots'), {'job': str(job.pk)})
    assert response.status_code == 403

    def unexpected_validation(value):
        pytest.fail('A denied job must not proceed to time validation')

    monkeypatch.setattr(services, '_datetime_value', unexpected_validation)
    with pytest.raises(services.DomainError) as denial:
        services.create_slot(people.other_employer, {'job_id': job.pk})
    assert denial.value.status == 403
    assert not Slot.objects.exists()


@pytest.mark.parametrize(('caller', 'endpoint', 'target'), [
    ('alice', 'api-jobs', None),
    ('alice', 'api-candidate', 'bob'),
    ('other_employer', 'api-job', 'job'),
    ('other_employer', 'api-application', 'application'),
])
def test_json_body_decoding_requires_role_and_target_access(
    caller, endpoint, target, client, people, job, interviewing, monkeypatch,
):
    client.force_login(getattr(people, caller))
    args = [] if target is None else [{'bob': people.bob.pk, 'job': job.pk, 'application': interviewing.pk}[target]]

    def unexpected_decode(value):
        pytest.fail('A denied request must not invoke the JSON decoder')

    monkeypatch.setattr(views, 'json', SimpleNamespace(loads=unexpected_decode))
    response = client.post(reverse(endpoint, args=args), data='{}', content_type='application/json')
    assert response.status_code == 403


@pytest.mark.parametrize('already_booked', [False, True])
def test_ineligible_application_is_decided_before_slot_lookup(
    already_booked, people, interviewing, slot, monkeypatch,
):
    if already_booked:
        Booking.objects.create(application=interviewing, slot=slot)
        reason = 'Application already has a booking'
    else:
        interviewing.status = Application.Status.REJECTED
        interviewing.save(update_fields=['status'])
        reason = 'Application must be Interviewing'

    original_lookup = services.get_object

    def lookup(model, *args, **kwargs):
        assert model is not Slot, 'Eligibility is decided before selecting the slot'
        return original_lookup(model, *args, **kwargs)

    monkeypatch.setattr(services, 'get_object', lookup)
    with pytest.raises(services.DomainError) as denial:
        services.book_slot(people.alice, interviewing.pk, slot.pk)
    assert (denial.value.status, denial.value.message) == (409, reason)
    assert Booking.objects.filter(application=interviewing).count() == int(already_booked)


def test_applicant_score_uses_the_required_skills_returned_in_the_same_row(
    client, people, job, interviewing, monkeypatch,
):
    client.force_login(people.employer)
    original_lookup = services.owned_job

    def lookup_then_edit(user, job_id):
        owned = original_lookup(user, job_id)
        Job.objects.filter(pk=job_id).update(required_skills=['Rust'])
        return owned

    monkeypatch.setattr(services, 'owned_job', lookup_then_edit)
    row = client.get(reverse('api-applicants', args=[job.pk])).json()['applications'][0]
    assert row['job']['required_skills'] == ['Rust']
    assert row['candidate']['skills'] == ['Python', 'SQL']
    assert row['score'] == 0
