"""Tests for kaplora.genie.qa: the QA report for one load.

The expected numbers are counted by hand from the 17 synthetic patients in
genie/synthetic_cases.py (15 loaded, 2 skipped).
"""

import json

import pytest

from kaplora.genie.qa import build_qa_report
from kaplora.genie.synthetic_cases import CASES
from kaplora.genie.transform import Skipped, transform_patient
from kaplora import diseases
from kaplora.decision_points import build_decision_points
from kaplora.lines_build import build_lines
from kaplora.ontology.classes import classes_by_drug
from kaplora.ontology.load import DEFAULT_ONTOLOGY_DIR, read_rows


@pytest.fixture(scope="module")
def report(rows_for, drug_index) -> dict:
    results = [transform_patient(rows_for(p.record_id), drug_index) for p in CASES]
    lines = {
        r.record_id: build_lines(r.events, r.advanced_disease_day, r.death_day, r.censor_day)
        for r in results
        if not isinstance(r, Skipped)
    }
    breast = diseases.get("breast")
    edges = read_rows(DEFAULT_ONTOLOGY_DIR / "edges.csv")
    classes = classes_by_drug([(r["from_id"], r["to_id"], r["relation"]) for r in edges])
    points = {
        r.record_id: build_decision_points(
            r.events, lines[r.record_id], r.advanced_disease_day, r.subtype, classes,
            breast.VISCERAL_SITES, breast.decision_features, breast.TUMOR_MARKERS,
            breast.decision_subtype, r.sex, r.age_dx_days)
        for r in results
        if not isinstance(r, Skipped)
    }
    return build_qa_report(results, lines, points)


def test_loaded_and_skipped_counts(report):
    assert (report["patients_loaded"], report["patients_skipped"]) == (19, 2)
    assert report["skipped_by_reason"] == {"missing_diagnosis_day": 1, "multiple_index_cancers": 1}


def test_counts_by_subtype_and_stage(report):
    assert report["by_hr"] == {"negative": 1, "positive": 17, "unknown": 1}
    assert report["by_her2"] == {"low": 15, "positive": 1, "unknown": 1, "zero": 2}
    assert report["by_stage"] == {"Stage II": 6, "Stage III": 1, "Stage IV": 12}
    # SYN-G17 is HER2-low but its HR status is unknown, so it is not counted here.
    assert report["hr_positive_her2_low"] == 14


def test_metastatic_lines_per_patient(report):
    # Keys are text because the report is stored as JSON.
    assert report["metastatic_lines_per_patient"] == {"0": 4, "1": 13, "2": 2}
    assert report["metastatic_lines"] == 17


def test_median_follow_up_is_days_from_diagnosis_to_last_known_alive(report):
    assert report["median_follow_up_days"] == 1500


def test_undefined_outcomes_are_counted_per_definition(report):
    # SYN-G11 (no follow-up after line start) and SYN-G12 (line after death).
    assert report["undefined_outcomes"] == {"pfs_i": 2, "pfs_m": 2, "pfs_i_or_m": 2, "pfs_i_and_m": 2}
    assert report["lines_after_death"] == 1


def test_lines_by_stop_reason(report):
    # 21 lines, adjuvant included. Progression: SYN-G01 (three), SYN-G07 line 1,
    # SYN-G10, SYN-G19's adjuvant line. Death: SYN-G16. Seven lines have no end
    # day and a living patient. The other seven ended with nothing to explain it.
    assert report["lines_by_stop_reason"] == {
        "death": 1, "not_recorded": 7, "ongoing": 7, "progression": 6}


def test_patients_without_a_sequencing_day(report):
    assert report["patients_without_sequencing_day"] == 1  # SYN-G04


def test_decision_points_without_a_marker_slope_by_reason(report):
    # 17 decision points: SYN-G01 (two) and SYN-G10 have a slope; SYN-G02 has
    # a single result; the other thirteen have no marker results.
    assert report["decision_points_without_tm_slope"] == {
        "no_results": 13, "one_result": 1, "span_too_short": 0}


def test_menopausal_status_and_basis_counts(report):
    # Postmenopausal: SYN-G01 (two points) and SYN-G21 after an adjuvant
    # aromatase inhibitor alone, SYN-G07's second line after first-line
    # letrozole, SYN-G18 by age. Premenopausal: SYN-G19 (goserelin ended 20
    # days before) and SYN-G20 (aged 35). The other ten are first decisions
    # at age 43 with no prior therapy.
    assert report["menopausal_by_status"] == {"postmenopausal": 5, "premenopausal": 2, "unknown": 10}
    assert report["menopausal_by_basis"] == {
        "age_60_or_over": 1, "age_under_40_no_chemotherapy": 1,
        "aromatase_inhibitor_without_ovarian_suppression": 4,
        "no_criterion": 10, "ovarian_suppression": 1}


def test_issues_are_grouped_by_kind_with_exact_text_and_count(report):
    assert report["issues"] == {
        "regimen_after_death": {"regimen 1": 1},
        "undocumented_value": {"ca_bca_er: Positive (weak)": 1},
        "unresolved_drug": {"unresolved:toremifene": 1},
    }


def test_report_is_json_and_names_no_patient(report):
    text = json.dumps(report)
    assert "SYN-" not in text


def test_empty_load():
    report = build_qa_report([], {})
    assert report["patients_loaded"] == 0
    assert report["median_follow_up_days"] is None
    assert report["decision_points_without_tm_slope"] == {
        "no_results": 0, "one_result": 0, "span_too_short": 0}
    assert (report["menopausal_by_status"], report["menopausal_by_basis"]) == ({}, {})
