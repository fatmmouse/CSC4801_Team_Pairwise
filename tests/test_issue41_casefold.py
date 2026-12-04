"""Issue #41: case-insensitive tie-breaks must treat caseless-equal names as equal.

Skill normalization intentionally stays lowercase (FP-MATCH-1); only the
display-name / title tie-break keys use Unicode case folding so that names
equal under caseless matching fall through to the stable ID tie-break.
"""
from django.contrib.auth import get_user_model

from recruit import services
from recruit.matching import match_score
from recruit.models import Application, Job


def test_caseless_equal_display_names_fall_back_to_candidate_id(people, fixture_password_hash):
    user_model = get_user_model()
    job = Job.objects.create(employer=people.employer, title='Open Role', description='Any skills.', required_skills=[])

    def candidate(username, display_name):
        return user_model.objects.create(
            username=username, email=f'{username}@example.test', password=fixture_password_hash,
            role='Candidate', display_name=display_name, skills=[],
        )

    first = candidate('strasse-a', 'Straße')
    second = candidate('strasse-b', 'STRASSE')
    assert first.pk < second.pk
    Application.objects.create(candidate=second, job=job)
    Application.objects.create(candidate=first, job=job)

    ranked = services.ranked_applicants(people.employer, job.pk)
    assert [a.score for a in ranked] == [100, 100]
    assert [a.candidate_id for a in ranked] == [first.pk, second.pk]


def test_caseless_equal_job_titles_fall_back_to_job_id(people):
    first = Job.objects.create(employer=people.employer, title='Straße Planner', description='d', required_skills=[])
    second = Job.objects.create(employer=people.employer, title='STRASSE PLANNER', description='d', required_skills=[])
    assert first.pk < second.pk

    ranked = [job.pk for job in services.ranked_jobs(people.bob) if job.pk in {first.pk, second.pk}]
    assert ranked == [first.pk, second.pk]


def test_skill_scoring_keeps_specified_lowercase_normalization():
    # FP-MATCH-1 specifies lowercase skill normalization; issue #41's reporter
    # withdrew the skill-score claim, so scoring is deliberately unchanged.
    assert match_score(['Python'], ['PYTHON']) == 100
    assert match_score(['Straße'], ['STRASSE']) == 0
