"""Tests for kaplora.genie.qa: the QA report for one load.

The expected numbers are counted by hand from the 17 synthetic patients in
genie/synthetic_cases.py (15 loaded, 2 skipped).
"""

import json

import pytest

from kaplora.genie.qa import build_qa_report
from kaplora.genie.synthetic_cases import CASES
from kaplora.genie.transform import Skipped, transform_patient
from kaplora.lines_build import build_lines


@pytest.fixture(scope="module")
def report(rows_for, drug_index) -> dict:
    results = [transform_patient(rows_for(p.record_id), drug_index) for p in CASES]
    lines = {
        r.record_id: build_lines(r.events, r.advanced_disease_day, r.death_day, r.censor_day)
        for r in results
        if not isinstance(r, Skipped)
    }
    return build_qa_report(results, lines)


def test_loaded_and_skipped_counts(report):
    assert (report["patients_loaded"], report["patients_skipped"]) == (15, 2)
    assert report["skipped_by_reason"] == {"missing_diagnosis_day": 1, "multiple_index_cancers": 1}


def test_counts_by_subtype_and_stage(report):
    assert report["by_hr"] == {"negative": 1, "positive": 13, "unknown": 1}
    assert report["by_her2"] == {"low": 11, "positive": 1, "unknown": 1, "zero": 2}
    assert report["by_stage"] == {"Stage II": 4, "Stage III": 1, "Stage IV": 10}
    # SYN-G17 is HER2-low but its HR status is unknown, so it is not counted here.
    assert report["hr_positive_her2_low"] == 10


def test_metastatic_lines_per_patient(report):
    # Keys are text because the report is stored as JSON.
    assert report["metastatic_lines_per_patient"] == {"0": 4, "1": 9, "2": 2}
    assert report["metastatic_lines"] == 13


def test_median_follow_up_is_days_from_diagnosis_to_last_known_alive(report):
    assert report["median_follow_up_days"] == 1500


def test_undefined_outcomes_are_counted_per_definition(report):
    # SYN-G11 (no follow-up after line start) and SYN-G12 (line after death).
    assert report["undefined_outcomes"] == {"pfs_i": 2, "pfs_m": 2, "pfs_i_or_m": 2, "pfs_i_and_m": 2}
    assert report["lines_after_death"] == 1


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
