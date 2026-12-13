"""Tests for kaplora.genie.events: the attribute keys each emitted event
carries, checked against the contract in docs/events.md."""

from dataclasses import replace

from kaplora.genie import columns as c
from kaplora.genie.events import build_events
from kaplora.genie.records import SampleCalls


def _events(rows_for, drug_index, record_id: str, event_type: str) -> list:
    rows = rows_for(record_id)
    events, _issues = build_events(rows, dx_day_from_birth=16000, drug_index=drug_index)
    return [e for e in events if e.event_type == event_type]


def test_diagnosis_event_is_day_zero_with_stage_and_histology(rows_for, drug_index):
    (event,) = _events(rows_for, drug_index, "SYN-G01", "diagnosis")
    assert event.day == 0
    assert event.attributes == {"stage": "Stage II", "histology": "Invasive ductal carcinoma"}


def test_biomarker_events_keep_raw_wording_at_day_zero(rows_for, drug_index):
    # Raw source text is stored; the derived category lives on patients.subtype.
    events = _events(rows_for, drug_index, "SYN-G02", "biomarker")
    assert [e.day for e in events] == [0, 0, 0]
    assert [e.attributes for e in events] == [
        {"marker": "ER", "specimen": "primary", "value": "Positive/elevated"},
        {"marker": "PR", "specimen": "primary", "value": "Positive/elevated"},
        {
            "marker": "HER2", "specimen": "primary",
            "ihc": "Score of 2+", "ish": "Negative not amplified",
            "value": "Negative/normal within normal limits",
        },
    ]


def test_metastasis_event_uses_our_site_word(rows_for, drug_index):
    events = _events(rows_for, drug_index, "SYN-G02", "metastasis")
    assert sorted((e.attributes["site"], e.attributes["status"], e.day) for e in events) == [
        ("bone", "new", 0),
        ("liver", "new", 0),
    ]


def test_treatment_events_carry_drug_id_and_regimen(rows_for, drug_index):
    starts = _events(rows_for, drug_index, "SYN-G02", "treatment_start")
    assert [e.attributes for e in starts] == [
        {"drug_id": "letrozole", "regimen": "1"},
        {"drug_id": "palbociclib", "regimen": "1"},
    ]
    # Still on treatment: no end events.
    assert _events(rows_for, drug_index, "SYN-G02", "treatment_end") == []


def test_redacted_drug_has_a_start_and_no_end(rows_for, drug_index):
    starts = _events(rows_for, drug_index, "SYN-G07", "treatment_start")
    ends = _events(rows_for, drug_index, "SYN-G07", "treatment_end")
    assert [(e.attributes["drug_id"], e.day) for e in starts] == [
        ("letrozole", 20),
        ("investigational_redacted", 420),
    ]
    assert [(e.attributes["drug_id"], e.day) for e in ends] == [("letrozole", 400)]


def test_assessment_events_carry_source_status_and_progressing(rows_for, drug_index):
    events = _events(rows_for, drug_index, "SYN-G10", "assessment")
    assert [(e.day, e.attributes) for e in events] == [
        (300, {"source": "imaging", "status": "Stable/No change", "progressing": False}),
        (400, {"source": "imaging", "status": "Progressing/Worsening/Enlarging", "progressing": True}),
        (300, {"source": "med_onc", "status": "Progressing/Worsening/Enlarging", "progressing": True}),
    ]


def test_mixed_response_is_not_progression(rows_for, drug_index):
    # Only "Progressing/Worsening/Enlarging" counts; "Mixed" is not a progression call.
    rows = rows_for("SYN-G10")
    rows.scans[1][c.IMAGING["status"]] = "Mixed"
    events, _ = build_events(rows, dx_day_from_birth=16000, drug_index=drug_index)
    imaging = [e for e in events if e.event_type == "assessment" and e.attributes["source"] == "imaging"]
    assert [e.attributes["progressing"] for e in imaging] == [False, False]


def test_death_event_is_re_anchored_to_diagnosis(rows_for, drug_index):
    (event,) = _events(rows_for, drug_index, "SYN-G16", "death")
    assert (event.day, event.attributes) == (260, {})


def test_living_patient_has_no_death_event(rows_for, drug_index):
    assert _events(rows_for, drug_index, "SYN-G01", "death") == []


def test_genomic_event_per_sequenced_sample_with_its_calls(rows_for, drug_index):
    # Calls attached by the reader reach the event; details are in test_genomic.py.
    rows = rows_for("SYN-G01")
    [panel] = rows.panel_tests
    sample_id = panel[c.PANEL_TEST["sample_id"]]
    rows = replace(rows, genomic={sample_id: SampleCalls(copy_number=[("ERBB2", "2")])})
    events, _ = build_events(rows, dx_day_from_birth=16000, drug_index=drug_index)
    [event] = [e for e in events if e.event_type == "genomic"]
    assert event.day == int(panel[c.PANEL_TEST["report_day"]])
    assert event.attributes["alterations"] == [{"gene": "ERBB2", "kind": "amplification"}]


def test_patient_without_a_panel_test_has_no_genomic_event(rows_for, drug_index):
    assert _events(rows_for, drug_index, "SYN-G04", "genomic") == []
