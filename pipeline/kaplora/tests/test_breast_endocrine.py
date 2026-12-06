"""Tests for the breast endocrine resistance rule (kaplora.diseases.breast_endocrine).

Definitions follow the ESMO ABC consensus guidelines. Each prior line is
given as plain values: its drugs' courses (classes, start, end, and the day
the patient progressed on that drug, if she did).
"""

import pytest

from kaplora import diseases
from kaplora.timeline import DrugCourse, PriorLine

AI, SERM, SERD, OFS = (
    "class:aromatase_inhibitor", "class:serm", "class:serd", "class:ovarian_suppression",
)
CDK, TAXANE, FLUORO = "class:cdk4_6_inhibitor", "class:taxane", "class:fluoropyrimidine"


def course(class_id: str, start: int, end: int | None, progressed_on_day: int | None = None) -> DrugCourse:
    return DrugCourse("drug", (class_id,), start, end, progressed_on_day)


def adjuvant(*courses: DrugCourse) -> PriorLine:
    return PriorLine(0, "adjuvant", min(c.start_day for c in courses), courses)


def metastatic(line_no: int, *courses: DrugCourse) -> PriorLine:
    return PriorLine(line_no, "metastatic", min(c.start_day for c in courses), courses)


def resistance(prior_lines: list[PriorLine], relapse_day: int | None = 0, hr: str = "positive"):
    result = diseases.get("breast").endocrine_resistance(hr, relapse_day, prior_lines)
    assert set(result) == {
        "endocrine_resistance", "endocrine_resistance_basis", "endocrine_resistance_classes"}
    return (
        result["endocrine_resistance"],
        result["endocrine_resistance_basis"],
        result["endocrine_resistance_classes"],
    )


def test_endocrine_classes():
    # A CDK4/6 inhibitor is not endocrine therapy on its own.
    assert diseases.get("breast").ENDOCRINE_CLASSES == frozenset({AI, SERM, SERD, OFS})


# --- adjuvant evidence ------------------------------------------------------


def test_relapse_in_the_first_two_years_of_adjuvant_therapy_is_primary():
    lines = [adjuvant(course(AI, 30, 400))]
    assert resistance(lines, relapse_day=400) == (
        "primary", "relapse_in_first_2_years_of_adjuvant_et", [AI])


@pytest.mark.parametrize("relapse_day,label", [
    (759, "primary"),  # 729 days after starting
    (760, "secondary"),  # 730 days: the first two years are over
])
def test_two_year_boundary(relapse_day, label):
    lines = [adjuvant(course(AI, 30, relapse_day))]
    assert resistance(lines, relapse_day=relapse_day)[0] == label


def test_relapse_on_adjuvant_therapy_after_two_years_is_secondary():
    lines = [adjuvant(course(AI, 30, 1000))]
    assert resistance(lines, relapse_day=1000) == (
        "secondary", "relapse_on_adjuvant_et_after_2_years", [AI])


def test_relapse_within_twelve_months_of_completing_is_secondary():
    lines = [adjuvant(course(AI, 30, 1800))]
    assert resistance(lines, relapse_day=2100) == (
        "secondary", "relapse_within_12_months_of_adjuvant_et", [AI])


@pytest.mark.parametrize("relapse_day,label", [
    (2165, "secondary"),  # 365 days after the last dose
    (2166, "sensitive"),  # 366 days
])
def test_twelve_month_boundary(relapse_day, label):
    lines = [adjuvant(course(AI, 30, 1800))]
    assert resistance(lines, relapse_day=relapse_day)[0] == label


def test_late_relapse_is_sensitive_and_names_no_class():
    lines = [adjuvant(course(AI, 30, 1800))]
    assert resistance(lines, relapse_day=2500) == (
        "sensitive", "relapse_more_than_12_months_after_adjuvant_et", [])


def test_adjuvant_therapy_with_no_recorded_end_is_unknown():
    # Still on it at relapse, or finished years before? The data cannot say.
    lines = [adjuvant(course(AI, 30, None))]
    assert resistance(lines, relapse_day=2500) == ("unknown", "adjuvant_et_end_not_recorded", [])


def test_tamoxifen_then_aromatase_inhibitor_is_one_course_but_names_the_drug_class_at_relapse():
    # Two years of tamoxifen, a switch to an aromatase inhibitor, relapse on it.
    # The label counts endocrine therapy as a whole (1370 days: past two years).
    # The class list says the relapse was on the aromatase inhibitor, not tamoxifen.
    lines = [adjuvant(course(SERM, 30, 760), course(AI, 760, 1400))]
    assert resistance(lines, relapse_day=1400) == (
        "secondary", "relapse_on_adjuvant_et_after_2_years", [AI])


def test_within_twelve_months_names_the_last_class_completed():
    lines = [adjuvant(course(SERM, 30, 760), course(AI, 760, 1800))]
    assert resistance(lines, relapse_day=2000)[2] == [AI]


def test_ovarian_suppression_with_tamoxifen_names_both():
    lines = [adjuvant(course(OFS, 30, 400), course(SERM, 30, 400))]
    assert resistance(lines, relapse_day=400) == (
        "primary", "relapse_in_first_2_years_of_adjuvant_et", [OFS, SERM])


def test_adjuvant_chemotherapy_only_is_endocrine_naive():
    lines = [adjuvant(course(TAXANE, 30, 120))]
    assert resistance(lines, relapse_day=900) == ("sensitive", "endocrine_naive", [])


def test_no_prior_therapy_is_endocrine_naive():
    # De novo metastatic, first decision.
    assert resistance([]) == ("sensitive", "endocrine_naive", [])


# --- metastatic evidence ----------------------------------------------------


def test_progression_within_six_months_of_first_line_is_primary():
    # Letrozole + palbociclib from day 20, progression on both at day 150.
    lines = [metastatic(1, course(AI, 20, 160, 150), course(CDK, 20, 160, 150))]
    assert resistance(lines) == (
        "primary", "progression_within_6_months_of_metastatic_et", [AI])


@pytest.mark.parametrize("progression_day,label", [
    (202, "primary"),  # 182 days after starting
    (203, "secondary"),  # 183 days
])
def test_six_month_boundary(progression_day, label):
    lines = [metastatic(1, course(AI, 20, None, progression_day))]
    assert resistance(lines)[0] == label


def test_progression_after_six_months_is_secondary():
    lines = [metastatic(1, course(AI, 20, 420, 400))]
    assert resistance(lines) == (
        "secondary", "progression_after_6_months_of_metastatic_et", [AI])


def test_metastatic_progression_overrides_the_adjuvant_label():
    # Primary on adjuvant evidence, then two years on first-line fulvestrant.
    lines = [adjuvant(course(AI, 30, 400)), metastatic(1, course(SERD, 420, 1200, 1150))]
    assert resistance(lines, relapse_day=400) == (
        "secondary", "progression_after_6_months_of_metastatic_et", [SERD])


def test_the_first_metastatic_endocrine_line_progressed_on_decides():
    # The guideline speaks of first-line endocrine therapy: a long second line
    # does not turn primary resistance into secondary.
    lines = [
        metastatic(1, course(AI, 20, 130, 120)),
        metastatic(2, course(SERD, 140, 900, 880)),
    ]
    assert resistance(lines)[0] == "primary"


def test_metastatic_chemotherapy_does_not_count():
    lines = [adjuvant(course(AI, 30, 400)), metastatic(1, course(FLUORO, 420, 600, 590))]
    assert resistance(lines, relapse_day=400)[:2] == (
        "primary", "relapse_in_first_2_years_of_adjuvant_et")


def test_endocrine_drug_dropped_before_the_progression_does_not_count():
    # Letrozole stopped long before the line's progression: not progressed on.
    lines = [metastatic(1, course(AI, 20, 100, None), course(FLUORO, 110, 600, 590))]
    assert resistance(lines) == ("sensitive", "no_progression_on_endocrine_therapy", [])


# --- hormone receptor status ------------------------------------------------


def test_hr_negative_is_not_applicable():
    lines = [adjuvant(course(AI, 30, 400))]
    assert resistance(lines, relapse_day=400, hr="negative") == ("not_applicable", "hr_negative", [])


def test_hr_unknown_is_unknown():
    assert resistance([], hr="unknown") == ("unknown", "hr_unknown", [])
