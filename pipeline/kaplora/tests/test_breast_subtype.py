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


# --- GENIE BPC BrCa v1.0-public wording (Variable Synopsis) ---------------
# The strings below are the documented cell values, not the bare
# "Positive"/"Negative" used above. Columns: ca_bca_er, ca_bca_pr,
# ca_bca_her2ihc_val, ca_bca_herish, ca_bca_her_summ.

POS, NEG = "Positive/elevated", "Negative/normal"
ISH_POS, ISH_NEG = "Positive [amplified]", "Negative not amplified"
SUMM_POS, SUMM_NEG = "Positive/elevated/amplified", "Negative/normal within normal limits"
NO_INFO = "Unknown or no information"
ISH_NONE = "Not documented in medical record"

GENIE_HR_CASES = [
    (POS, POS, "positive"),
    (POS, NEG, "positive"),  # either receptor positive is HR positive
    (NEG, NEG, "negative"),
    ("Borderline", NEG, "unknown"),  # borderline is not a result either way
    (NEG, "Test not done", "unknown"),
    (NEG, "Test ordered/results not in chart", "unknown"),
    (NO_INFO, NO_INFO, "unknown"),
    ("Not applicable", "Not applicable", "unknown"),
]


@pytest.mark.parametrize("er,pr,expected", GENIE_HR_CASES)
def test_hr_status_genie_wording(er, pr, expected):
    assert derive_subtype(er, pr, "Score of 1+", ISH_NONE, SUMM_NEG)["hr"] == expected


# (her2_ihc, her2_ish, her2_summary) -> expected her2 category
GENIE_HER2_CASES = [
    ("Score of 3+", ISH_NONE, SUMM_POS, "positive"),
    ("Score of 2+", ISH_POS, SUMM_POS, "positive"),
    ("Score of 2+", ISH_NEG, SUMM_NEG, "low"),  # 2+ and not amplified is HER2-low
    ("Score of 1+", ISH_NONE, SUMM_NEG, "low"),
    ("Score of 1+", ISH_POS, SUMM_POS, "positive"),  # amplified wins over a low IHC
    ("Score 0", ISH_NONE, SUMM_NEG, "zero"),
    ("Score of 2+", "Equivocal", SUMM_NEG, "unknown"),  # equivocal ISH does not resolve a 2+
    ("Score of 2+", ISH_NONE, SUMM_POS, "positive"),  # 2+ without ISH: summary call decides
    ("Score of 2+", ISH_NONE, NO_INFO, "unknown"),
    # Open question (docs/rules/subtype.md): a negative summary on a 2+ implies
    # a non-amplified ISH, but without the ISH result itself we do not call it low.
    ("Score of 2+", ISH_NONE, SUMM_NEG, "unknown"),
    ("Test not done", ISH_NONE, SUMM_POS, "positive"),
    ("Test not done", ISH_NEG, SUMM_NEG, "unknown"),  # negative without IHC cannot split low from zero
    (NO_INFO, ISH_NONE, NO_INFO, "unknown"),
    ("Not applicable", ISH_NONE, "Borderline/equivocal/indeterminant", "unknown"),
]


@pytest.mark.parametrize("ihc,ish,summary,expected", GENIE_HER2_CASES)
def test_her2_category_genie_wording(ihc, ish, summary, expected):
    assert derive_subtype(POS, POS, ihc, ish, summary)["her2"] == expected


@pytest.mark.parametrize("unseen", ["Positive, weak", "Positive (low)", "Negative?", "Pos"])
def test_unrecognised_wording_counts_as_missing(unseen):
    # An exact list, not a prefix match: new wording should surface as
    # unknown and be looked at, not be silently read as a result.
    assert derive_subtype(unseen, None, None, unseen, unseen) == {"hr": "unknown", "her2": "unknown"}


def test_surrounding_spaces_are_ignored():
    # The synopsis prints some values with trailing spaces.
    assert derive_subtype(" Positive/elevated ", None, "Score of 1+ ", None, None) == {
        "hr": "positive",
        "her2": "low",
    }
