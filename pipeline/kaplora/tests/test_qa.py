"""Tests for kaplora.genie.qa: the QA report for one load.

The expected numbers are counted by hand from the 25 synthetic patients in
genie/synthetic_cases.py (23 loaded, 2 skipped).
"""

import json

import pytest

from kaplora.genie.qa import build_qa_report
from kaplora.genie.records import Issue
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
    assert (report["patients_loaded"], report["patients_skipped"]) == (23, 2)
    assert report["skipped_by_reason"] == {"missing_diagnosis_day": 1, "multiple_index_cancers": 1}


def test_counts_by_subtype_and_stage(report):
    assert report["by_hr"] == {"negative": 1, "positive": 21, "unknown": 1}
    assert report["by_her2"] == {"low": 19, "positive": 1, "unknown": 1, "zero": 2}
    assert report["by_stage"] == {"Stage II": 9, "Stage III": 1, "Stage IV": 13}
    # SYN-G17 is HER2-low but its HR status is unknown, so it is not counted here.
    assert report["hr_positive_her2_low"] == 18


def test_metastatic_lines_per_patient(report):
    # Keys are text because the report is stored as JSON.
    assert report["metastatic_lines_per_patient"] == {"0": 4, "1": 17, "2": 2}
    assert report["metastatic_lines"] == 21


def test_median_follow_up_is_days_from_diagnosis_to_last_known_alive(report):
    assert report["median_follow_up_days"] == 1500


def test_undefined_outcomes_are_counted_per_definition(report):
    # SYN-G11 (no follow-up after line start) and SYN-G12 (line after death).
    assert report["undefined_outcomes"] == {"pfs_i": 2, "pfs_m": 2, "pfs_i_or_m": 2, "pfs_i_and_m": 2}
    assert report["lines_after_death"] == 1


def test_lines_by_stop_reason(report):
    # 27 lines, adjuvant included. Progression: SYN-G01 (three), SYN-G07 line 1,
    # SYN-G10, the adjuvant lines of SYN-G19 and SYN-G25 (both end on the
    # relapse day). Death: SYN-G16. Eleven lines have no end day and a living
    # patient. The other eight ended with nothing to explain it, including
    # SYN-G24's adjuvant letrozole, which ended 170 days before the relapse.
    assert report["lines_by_stop_reason"] == {
        "death": 1, "not_recorded": 8, "ongoing": 11, "progression": 7}


def test_patients_without_a_sequencing_day(report):
    assert report["patients_without_sequencing_day"] == 1  # SYN-G04


def test_decision_points_without_a_marker_slope_by_reason(report):
    # 21 decision points: SYN-G01 (two) and SYN-G10 have a slope; SYN-G02 has
    # a single result; the other seventeen have no marker results.
    assert report["decision_points_without_tm_slope"] == {
        "no_results": 17, "one_result": 1, "span_too_short": 0}


def test_menopausal_status_and_basis_counts(report):
    # Postmenopausal: SYN-G01 (two points) and SYN-G21 after an adjuvant
    # aromatase inhibitor alone, SYN-G07's second line after first-line
    # letrozole, SYN-G18 by age, SYN-G24 and SYN-G25 after an adjuvant
    # aromatase inhibitor (tamoxifen before it says nothing either way).
    # Premenopausal: SYN-G19 (goserelin ended 20 days before) and SYN-G20
    # (aged 35). The other twelve are first decisions at age 43 with no prior
    # therapy.
    assert report["menopausal_by_status"] == {"postmenopausal": 7, "premenopausal": 2, "unknown": 12}
    assert report["menopausal_by_basis"] == {
        "age_60_or_over": 1, "age_under_40_no_chemotherapy": 1,
        "aromatase_inhibitor_without_ovarian_suppression": 6,
        "no_criterion": 12, "ovarian_suppression": 1}


def test_issues_are_grouped_by_kind_with_exact_text_and_count(report):
    assert report["issues"] == {
        "drug_without_start": {"regimen 1": 1},  # SYN-G23's palbociclib
        "genomic_sample_without_report_day": {"SYNPANEL": 1},  # SYN-G07's second sample
        "metastasis_without_day": {"liver": 1},  # SYN-G22
        "regimen_after_death": {"regimen 1": 1},
        "undocumented_value": {"ca_bca_er: Positive (weak)": 1},
        "unresolved_drug": {"unresolved:toremifene": 1},
    }



def test_genomic_counts(report):
    # 22 loaded patients have a panel test (SYN-G04 has none); SYN-G21 has a
    # second, metastatic sample. SYN-G07's second sample has no report day and
    # SYN-G08's has no panel-test row, so neither is an event.
    assert report["genomic_events"] == 23
    assert report["genomic_by_specimen"] == {"metastatic": 1, "primary": 21, "unknown": 1}  # SYN-G05: local recurrence
    assert report["genomic_events_without_alterations"] == 20


def test_alteration_counts(report):
    assert report["alterations_by_kind"] == {"amplification": 1, "deletion": 1, "fusion": 2, "mutation": 5}
    # Patients, not samples: compared with known frequencies on the real load.
    assert report["patients_by_alteration"] == {
        "CCDC170 fusion": 1, "ESR1 fusion": 1, "ESR1 mutation": 1,  # SYN-G03, SYN-G03, SYN-G21
        "FGFR1 amplification": 1, "KMT2C mutation": 1,  # KMT2C: SYN-G03, off the panel on purpose
        "PIK3CA mutation": 2, "PTEN mutation": 1,  # PIK3CA: SYN-G02, SYN-G21
        "RB1 deletion": 1,
    }



def test_line_reconciliation_counts(report):
    # docs/line-rule-validation.md. One regimen per metastatic line except
    # SYN-G15's swap without progression and SYN-G06's restart after a
    # 120-day break; seven adjuvant regimens; no structural issue.
    assert report["line_reconciliation"] == {
        "adjuvant": 7, "line_start": 21, "merged_after_break": 1, "merged_switch": 1,
    }
    assert not {"regimen_in_no_line", "regimen_in_several_lines", "lines_not_in_regimen_order",
                "regimen_number_not_in_start_order"} & set(report["issues"])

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
    assert (report["genomic_events"], report["genomic_events_without_alterations"]) == (0, 0)
    assert (report["alterations_by_kind"], report["patients_by_alteration"]) == ({}, {})
    assert report["line_reconciliation"] == {
        "adjuvant": 0, "line_start": 0, "merged_after_break": 0, "merged_switch": 0}


def test_load_level_issues_are_counted_with_patient_issues():
    report = build_qa_report([], {}, None, [
        Issue("genomic_sample_without_panel_test", "mutations"),
        Issue("genomic_sample_without_panel_test", "mutations"),
        Issue("genomic_sample_without_panel_test", "cna"),
    ])
    assert report["issues"] == {"genomic_sample_without_panel_test": {"cna": 1, "mutations": 2}}
