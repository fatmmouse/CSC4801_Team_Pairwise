import pytest

from recruit import services


def test_fp_auth_3_foreign_profile_denied_before_lookup(people, django_assert_num_queries):
    with django_assert_num_queries(0), pytest.raises(services.DomainError) as denial:
        services.candidate_profile(people.alice, people.bob.pk)
    assert denial.value.status == 403
