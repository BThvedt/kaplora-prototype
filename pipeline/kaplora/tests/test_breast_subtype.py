# tests/test_breast_subtype.py
import pytest
from kaplora.diseases.breast import derive_subtype

# (er, pr, her2_ihc, her2_ish, her2_summary) -> expected her2 category
HER2_CASES = [
    ("Positive", "Positive", "Score of 3+", None, None, "positive"),
    ("Positive", "Positive", "Score of 3+", "Negative", None, "positive"),  # 3+ wins over ISH
    ("Positive", "Positive", "Score of 2+", "Positive", None, "positive"),
    ("Positive", "Positive", "Score of 2+", "Negative", None, "low"),
    ("Positive", "Positive", "Score of 2+", None, None, "unknown"),        # 2+ needs ISH
    ("Positive", "Positive", "Score of 1+", None, None, "low"),
    ("Positive", "Positive", "Score 0", None, None, "zero"),
    ("Positive", "Positive", None, None, "Negative", "unknown"),           # can't split low vs zero
    ("Positive", "Positive", None, None, "Positive", "positive"),
    ("Positive", "Positive", None, None, None, "unknown"),
]


@pytest.mark.parametrize("er,pr,ihc,ish,summary,expected", HER2_CASES)
def test_her2_category(er, pr, ihc, ish, summary, expected):
    assert derive_subtype(er, pr, ihc, ish, summary)["her2"] == expected


HR_CASES = [
    ("Positive", "Positive", "positive"),
    ("Positive", "Negative", "positive"),
    ("Negative", "Positive", "positive"),
    ("Negative", "Negative", "negative"),
    ("Negative", None, "unknown"),      # one negative, one missing: can't call it
    (None, None, "unknown"),
]


@pytest.mark.parametrize("er,pr,expected", HR_CASES)
def test_hr_status(er, pr, expected):
    assert derive_subtype(er, pr, "Score of 1+", None, None)["hr"] == expected


def test_returns_only_expected_keys():
    result = derive_subtype("Positive", "Negative", "Score of 1+", None, None)
    assert set(result.keys()) == {"hr", "her2"}


def test_is_case_insensitive():
    assert derive_subtype("positive", "NEGATIVE", "score of 1+", None, None) == {
        "hr": "positive",
        "her2": "low",
    }