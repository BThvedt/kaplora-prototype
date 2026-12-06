"""Tests for the breast menopausal status rule (kaplora.diseases.breast_menopausal).

The rule and its reasoning are in docs/rules/menopausal.md. A status is
given only when a trustworthy criterion fires; everything else is unknown.
Only therapy before the decision day is passed in.
"""

import pytest

from kaplora import diseases
from kaplora.timeline import DrugCourse, PriorLine

AI, OFS, SERM = "class:aromatase_inhibitor", "class:ovarian_suppression", "class:serm"
TAXANE, TOP1 = "class:taxane", "payload_class:top1_payload"
AS_OF = 2000


def course(class_id: str | None, start: int, end: int | None) -> DrugCourse:
    return DrugCourse("drug", () if class_id is None else (class_id,), start, end, None)


def prior(*courses: DrugCourse) -> list[PriorLine]:
    return [PriorLine(0, "adjuvant", min(c.start_day for c in courses), courses)] if courses else []


def status(age: float | None, *courses: DrugCourse, sex: str | None = "Female"):
    result = diseases.get("breast").menopausal_status(sex, age, AS_OF, prior(*courses))
    assert set(result) == {"menopausal", "menopausal_basis"}
    return result["menopausal"], result["menopausal_basis"]


def test_cut_offs_are_placeholders():
    breast = diseases.get("breast")
    assert (breast.POSTMENOPAUSAL_AGE, breast.PREMENOPAUSAL_AGE) == (60, 40)  # VERIFY
    assert breast.SUPPRESSION_RECENT_DAYS == 365  # VERIFY


# --- postmenopausal ----------------------------------------------------------


@pytest.mark.parametrize("age,expected", [
    (60.0, ("postmenopausal", "age_60_or_over")),
    (71.3, ("postmenopausal", "age_60_or_over")),
    (59.99, ("unknown", "no_criterion")),  # age alone is near a coin flip between 40 and 59
])
def test_age_sixty_or_over(age, expected):
    assert status(age) == expected


def test_aromatase_inhibitor_given_alone_is_postmenopausal():
    # Strongest signal: her oncologist, with the labs in hand, gave an AI
    # with no ovarian suppression.
    assert status(50, course(AI, 100, 900)) == (
        "postmenopausal", "aromatase_inhibitor_without_ovarian_suppression")


def test_treatment_signal_is_the_basis_when_age_also_fires():
    assert status(65, course(AI, 100, 900))[1] == "aromatase_inhibitor_without_ovarian_suppression"


def test_aromatase_inhibitor_with_overlapping_suppression_is_not_a_postmenopausal_signal():
    # AI plus goserelin is how a premenopausal woman is given an AI; both ended long ago.
    assert status(50, course(AI, 100, 900), course(OFS, 100, 900)) == ("unknown", "no_criterion")


def test_partial_overlap_still_counts_as_overlap():
    # Suppression stopped while the AI went on: she may have reached menopause, or not.
    assert status(50, course(AI, 100, 1500), course(OFS, 100, 400)) == ("unknown", "no_criterion")


def test_a_later_aromatase_inhibitor_alone_after_earlier_suppression():
    # Tamoxifen + goserelin years ago, then an AI on its own.
    assert status(50, course(SERM, 100, 500), course(OFS, 100, 500), course(AI, 900, 1500)) == (
        "postmenopausal", "aromatase_inhibitor_without_ovarian_suppression")


# --- premenopausal -----------------------------------------------------------


def test_ongoing_ovarian_suppression_is_premenopausal():
    assert status(45, course(OFS, 1500, None)) == ("premenopausal", "ovarian_suppression")


@pytest.mark.parametrize("ended,expected", [
    (AS_OF - 365, ("premenopausal", "ovarian_suppression")),  # ended 12 months before
    (AS_OF - 366, ("unknown", "no_criterion")),
])
def test_suppression_ended_within_twelve_months(ended, expected):
    assert status(45, course(OFS, 1000, ended)) == expected


@pytest.mark.parametrize("age,expected", [
    (39.99, ("premenopausal", "age_under_40_no_chemotherapy")),
    (40.0, ("unknown", "no_criterion")),
])
def test_under_forty_with_no_chemotherapy(age, expected):
    assert status(age) == expected
    assert status(age, course(SERM, 100, 900)) == expected  # tamoxifen is not chemotherapy


@pytest.mark.parametrize("class_id", [TAXANE, TOP1])
def test_under_forty_after_chemotherapy_is_unknown(class_id):
    # Chemotherapy can cause ovarian failure; an ADC delivers a cytotoxic too.
    assert status(35, course(class_id, 100, 200)) == ("unknown", "no_criterion")


def test_under_forty_with_an_unidentified_prior_drug_is_unknown():
    # A redacted or unresolved drug might have been chemotherapy.
    assert status(35, course(None, 100, 200)) == ("unknown", "no_criterion")


def test_suppression_is_the_basis_when_age_also_fires():
    assert status(35, course(OFS, 1500, None))[1] == "ovarian_suppression"


# --- conflicts and the rest --------------------------------------------------


def test_both_sides_firing_is_unknown_and_marked_as_a_conflict():
    # Aged 62 and on goserelin: one of the two facts is wrong.
    assert status(62, course(OFS, 1500, None)) == ("unknown", "conflict")
    # An AI alone years ago, then recent suppression.
    assert status(50, course(AI, 100, 500), course(OFS, 1500, None)) == ("unknown", "conflict")


def test_no_age_and_no_treatment_signal_is_unknown():
    assert status(None) == ("unknown", "no_criterion")


def test_treatment_signal_works_without_an_age():
    assert status(None, course(AI, 100, 900))[0] == "postmenopausal"


@pytest.mark.parametrize("sex", ["Male", "male", " MALE "])
def test_male_is_not_applicable(sex):
    assert status(65, course(AI, 100, 900), sex=sex) == ("not_applicable", "male")


@pytest.mark.parametrize("sex", [None, "", "Unknown", "Not Collected", "Other"])
def test_sex_other_than_female_or_male_is_unknown(sex):
    assert status(65, sex=sex) == ("unknown", "sex_not_female_or_male")


def test_chemotherapy_classes():
    assert diseases.get("breast").CHEMOTHERAPY_CLASSES == frozenset({
        "class:taxane", "class:anthracycline", "class:platinum", "class:alkylating_agent",
        "class:antimetabolite", "class:fluoropyrimidine", "class:microtubule_inhibitor",
        "class:microtubule_agent", "payload_class:top1_payload", "payload_class:microtubule_payload",
    })
