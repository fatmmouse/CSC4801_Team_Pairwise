import pytest

from recruit.matching import match_score, normalize_skills


@pytest.mark.parametrize(
    'candidate,required,expected',
    [
        (['Python', 'SQL'], ['Python', 'SQL'], 100),
        (['Python'], ['Python', 'SQL'], 50),
        (['Rust'], ['Python', 'SQL'], 0),
        ([], [], 100),
        ([' Python ', 'PYTHON', '', '  '], ['python', ' SQL ', 'sql'], 50),
        (['Python'], ['Python', 'SQL', 'Rust'], 33),
    ],
)
def test_fp_match_1_examples_normalization_and_floor(candidate, required, expected):
    result = match_score(candidate, required)
    assert result == expected
    assert type(result) is int
    assert 0 <= result <= 100


def test_fp_match_1_normalization_removes_empty_and_duplicate_skills():
    assert set(normalize_skills([' Python ', 'PYTHON', ' SQL ', '', ' '])) == {'python', 'sql'}
