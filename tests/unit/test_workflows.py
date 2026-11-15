import pytest

from recruit import services
from recruit.models import Application, Job


pytestmark = pytest.mark.django_db


def rejected(status, operation, *args, **kwargs):
    with pytest.raises(services.DomainError) as error:
        operation(*args, **kwargs)
    assert error.value.status == status


def test_fp_can_1_profile_and_private_resume_rules(people):
    services.update_candidate(people.alice, people.alice.pk, {
        'display_name': 'Alice Updated', 'skills': [' Rust ', 'RUST', 'SQL'], 'resume': 'Replacement resume',
    })
    people.alice.refresh_from_db()
    assert people.alice.display_name == 'Alice Updated'
    assert set(services.normalize_skills(people.alice.skills)) == {'rust', 'sql'}
    assert people.alice.resume == 'Replacement resume'
    for other in [people.bob, people.employer]:
        rejected(403, services.update_candidate, other, people.alice.pk, {'resume': 'stolen'})
    people.alice.refresh_from_db()
    assert people.alice.resume == 'Replacement resume'


def test_fp_can_2_recommendations_preserve_fields_and_rank_all_jobs(people, job):
    lower = Job.objects.create(employer=people.other_employer, title='Rust Engineer', description='Rust details', required_skills=['Rust'])
    empty = Job.objects.create(employer=people.employer, title='Generalist', description='General details', required_skills=[])
    rows = services.ranked_jobs(people.alice)
    assert {row.pk for row in rows} == {job.pk, lower.pk, empty.pk}
    assert [row.score for row in rows] == [100, 100, 0]
    assert all(row.title and row.description and row.employer.company_name for row in rows)
    assert all(isinstance(row.required_skills, list) for row in rows)


def test_fp_match_1_both_tie_breakers(people, job):
    # Titles are deliberately created out of alphabetical order, so sorting only
    # by database insertion order cannot accidentally satisfy this requirement.
    job.title = 'zeta'
    job.save()
    first_alpha = Job.objects.create(employer=people.employer, title='ALPHA', description='second', required_skills=['Python', 'SQL'])
    second_alpha = Job.objects.create(employer=people.employer, title='alpha', description='third', required_skills=[])
    assert [row.pk for row in services.ranked_jobs(people.alice)] == [first_alpha.pk, second_alpha.pk, job.pk]
    people.alice.display_name = 'zeta'
    people.alice.skills = ['Python']
    people.alice.save()
    people.bob.display_name = 'ALEX'
    people.bob.save()
    from recruit.models import User
    third = User.objects.create(username='third', role='Candidate', display_name='alex', skills=['Python'])
    first = Application.objects.create(candidate=people.alice, job=job)
    second = Application.objects.create(candidate=people.bob, job=job)
    third_application = Application.objects.create(candidate=third, job=job)
    assert [row.pk for row in services.ranked_applicants(people.employer, job.pk)] == [second.pk, third_application.pk, first.pk]


def test_fp_can_3_pending_duplicate_and_application_owner(people, job):
    application = services.apply_to_job(people.alice, job.pk)
    assert application.status == 'Pending'
    rejected(409, services.apply_to_job, people.alice, job.pk)
    assert Application.objects.filter(candidate=people.alice, job=job).count() == 1
    rejected(403, services.apply_to_job, people.employer, job.pk)
    rejected(403, services.set_application_status, people.alice, application.pk, 'Accepted')
    rejected(403, services.set_application_status, people.other_employer, application.pk, 'Accepted')
    application.refresh_from_db()
    assert application.status == 'Pending'


def test_fp_emp_1_company_profile(people):
    services.update_company(people.employer, {'company_name': 'Updated Co', 'company_description': 'Updated description'})
    people.employer.refresh_from_db()
    assert people.employer.company_name == 'Updated Co'
    assert people.employer.company_description == 'Updated description'
    rejected(403, services.update_company, people.alice, {'company_name': 'Wrong role', 'company_description': 'No'})


def test_fp_emp_2_job_validation_and_deletion(people):
    data = {'title': ' Analyst ', 'description': ' Description ', 'required_skills': []}
    job = services.create_job(people.employer, data)
    assert job.employer_id == people.employer.pk
    assert job.title.strip() == 'Analyst'
    assert job.required_skills == []
    for changes in [{'title': ''}, {'title': '  '}, {'description': ''}, {'description': '  '}]:
        rejected(400, services.create_job, people.employer, {**data, **changes})
    rejected(403, services.create_job, people.alice, data)
    rejected(403, services.update_job, people.other_employer, job.pk, data)
    rejected(403, services.delete_job, people.other_employer, job.pk)
    services.update_job(people.employer, job.pk, {**data, 'title': 'Revised Analyst'})
    job.refresh_from_db()
    assert job.title == 'Revised Analyst'
    services.delete_job(people.employer, job.pk)
    assert not Job.objects.filter(pk=job.pk).exists()


def test_fp_emp_2_job_with_application_cannot_be_deleted(people, job):
    application = services.apply_to_job(people.alice, job.pk)
    rejected(409, services.delete_job, people.employer, job.pk)
    assert Job.objects.filter(pk=job.pk).exists()
    assert Application.objects.filter(pk=application.pk).exists()


def test_fp_emp_2_job_with_slot_cannot_be_deleted(people, job, slot):
    rejected(409, services.delete_job, people.employer, job.pk)
    assert Job.objects.filter(pk=job.pk).exists()
    assert job.slots.filter(pk=slot.pk).exists()


def test_fp_emp_3_applicant_fields_order_status_and_role(people, job):
    first = services.apply_to_job(people.alice, job.pk)
    second = services.apply_to_job(people.bob, job.pk)
    rows = services.ranked_applicants(people.employer, job.pk)
    assert [row.pk for row in rows] == [first.pk, second.pk]
    assert [row.score for row in rows] == [100, 50]
    assert rows[0].candidate.display_name == 'alice'
    assert rows[0].candidate.skills == ['Python', 'SQL']
    assert rows[0].status == 'Pending'
    for status in ['Pending', 'Interviewing', 'Rejected', 'Accepted']:
        services.set_application_status(people.employer, first.pk, status)
        first.refresh_from_db()
        assert first.status == status
    rejected(400, services.set_application_status, people.employer, first.pk, 'Hired')
    rejected(403, services.ranked_applicants, people.other_employer, job.pk)
    rejected(403, services.ranked_applicants, people.alice, job.pk)


@pytest.mark.parametrize('changes', [
    {'display_name': ''}, {'skills': [42]}, {'skills': {'python': True}},
    {'resume': ['not-text']},
])
def test_fp_can_1_invalid_profile_does_not_change_persisted_fields(people, changes):
    before = (people.alice.display_name, people.alice.skills, people.alice.resume)
    data = {'display_name': 'Updated', 'skills': ['SQL'], 'resume': 'Valid replacement', **changes}
    rejected(400, services.update_candidate, people.alice, people.alice.pk, data)
    people.alice.refresh_from_db()
    assert (people.alice.display_name, people.alice.skills, people.alice.resume) == before


def test_fp_can_1_profile_update_cannot_change_role_or_identity(people):
    services.update_candidate(people.alice, people.alice.pk, {
        'display_name': 'Updated', 'skills': [], 'resume': 'New text',
        'role': 'Employer', 'id': people.bob.pk, 'username': 'bob',
    })
    people.alice.refresh_from_db()
    assert people.alice.role == 'Candidate'
    assert people.alice.username == 'alice'
    assert people.bob.resume == 'Bob private resume'


@pytest.mark.parametrize('changes', [{'company_name': ''}, {'company_description': ''}])
def test_fp_emp_1_invalid_company_update_does_not_change_database(people, changes):
    before = (people.employer.company_name, people.employer.company_description)
    rejected(400, services.update_company, people.employer, {'company_name': 'New', 'company_description': 'New', **changes})
    people.employer.refresh_from_db()
    assert (people.employer.company_name, people.employer.company_description) == before


@pytest.mark.parametrize('changes', [{'title': ''}, {'description': ''}, {'required_skills': [False]}])
def test_fp_emp_2_invalid_update_does_not_partially_change_job(people, job, changes):
    before = (job.title, job.description, job.required_skills)
    rejected(400, services.update_job, people.employer, job.pk, {'title': 'New', 'description': 'New', 'required_skills': ['Rust'], **changes})
    job.refresh_from_db()
    assert (job.title, job.description, job.required_skills) == before


def test_fp_emp_2_supplied_owner_cannot_override_authenticated_owner(people):
    job = services.create_job(people.employer, {'title': 'New', 'description': 'New', 'required_skills': [], 'employer_id': people.other_employer.pk})
    assert job.employer_id == people.employer.pk
