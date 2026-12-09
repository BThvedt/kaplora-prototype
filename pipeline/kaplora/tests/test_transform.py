"""Tests for kaplora.genie.transform: one patient's GENIE rows -> patient
fields, events and QA issues, or a skip.

The round-trip tests go truth -> synthetic rows -> transform and compare the
result with the truth the rows were written from.
"""

import pytest

from kaplora.genie import columns as c
from kaplora.genie import drugs
from kaplora.genie import values as v
from kaplora.genie.synthetic_cases import CASES
from kaplora.genie.transform import Issue, Loaded, Skipped, transform_patient

LOADED_IDS = [p.record_id for p in CASES if p.expect_skip is None]
SKIPPED_IDS = [p.record_id for p in CASES if p.expect_skip is not None]


def _of_type(loaded: Loaded, event_type: str) -> list:
    return [e for e in loaded.events if e.event_type == event_type]


# --- skips ------------------------------------------------------------------


@pytest.mark.parametrize("record_id", SKIPPED_IDS)
def test_skipped_patients_carry_their_reason(record_id, rows_for, truth, drug_index):
    result = transform_patient(rows_for(record_id), drug_index)
    assert result == Skipped(record_id, truth(record_id).expect_skip)


def test_two_diagnosis_rows_skip_even_if_the_count_cell_says_one(rows_for, drug_index):
    # The rows are what we would have to choose between; trust them over the count.
    rows = rows_for("SYN-G13")
    rows.patient[c.PATIENT["index_cancer_count"]] = "1"
    assert transform_patient(rows, drug_index).reason == "multiple_index_cancers"


# --- round trip -------------------------------------------------------------


@pytest.mark.parametrize("record_id", LOADED_IDS)
def test_round_trip_patient_fields(record_id, rows_for, truth, drug_index):
    p = truth(record_id)
    got = transform_patient(rows_for(record_id), drug_index)
    assert isinstance(got, Loaded)
    assert (got.record_id, got.disease) == (record_id, "breast")
    # Death and last-alive were written from birth; they come back from diagnosis.
    assert got.death_day == p.death_day
    assert got.censor_day == p.last_alive_day
    assert got.sequencing_day == p.sequencing_day
    assert got.stage_dx == p.stage
    first_met = min((m.day for m in p.mets if m.day is not None), default=None)
    assert got.advanced_disease_day == first_met
    assert got.de_novo_metastatic == (first_met == 0)
    if p.expect_hr is not None:
        assert got.subtype["hr"] == p.expect_hr
    if p.expect_her2 is not None:
        assert got.subtype["her2"] == p.expect_her2


@pytest.mark.parametrize("record_id", LOADED_IDS)
def test_round_trip_treatment_events(record_id, rows_for, truth, drug_index):
    p = truth(record_id)
    got = transform_patient(rows_for(record_id), drug_index)
    starts, ends = set(), set()
    for regimen in p.regimens:
        for drug in regimen.drugs:
            if drug.start_day is None:
                continue  # cannot be placed in time: no start event and no end event
            drug_id = drugs.resolve(drug.name, drug_index)
            starts.add((str(regimen.number), drug_id, drug.start_day))
            # A redacted drug's end day is a mask (end = start), not a real end.
            if drug.end_day is not None and drug_id != drugs.REDACTED_DRUG_ID:
                ends.add((str(regimen.number), drug_id, drug.end_day))

    def as_set(event_type: str) -> set:
        return {(e.attributes["regimen"], e.attributes["drug_id"], e.day) for e in _of_type(got, event_type)}

    assert as_set("treatment_start") == starts
    assert as_set("treatment_end") == ends


@pytest.mark.parametrize("record_id", LOADED_IDS)
def test_round_trip_assessments_and_metastases(record_id, rows_for, truth, drug_index):
    p = truth(record_id)
    got = transform_patient(rows_for(record_id), drug_index)
    progressing = v.STATUS_PROGRESSING
    expected = {("imaging", a.day, a.status == progressing) for a in p.scans}
    expected |= {("med_onc", a.day, a.status == progressing) for a in p.visits}
    assert {
        (e.attributes["source"], e.day, e.attributes["progressing"]) for e in _of_type(got, "assessment")
    } == expected
    assert {(e.attributes["site"], e.day) for e in _of_type(got, "metastasis")} == {
        (v.SITE_FROM_SOURCE.get(m.site, m.site), m.day) for m in p.mets
        if m.day is not None  # a site with no day cannot be placed in time
    }
    assert [e.day for e in _of_type(got, "death")] == ([] if p.death_day is None else [p.death_day])
    assert [(e.day, e.attributes["marker"], e.attributes["value"], e.attributes["unit"])
            for e in _of_type(got, "lab")] == [(m.day, m.marker, m.value, m.unit) for m in p.markers]


# --- patient fields ---------------------------------------------------------


def test_demographics_are_copied_raw(rows_for, drug_index):
    got = transform_patient(rows_for("SYN-G01"), drug_index)
    assert (got.sex, got.institution, got.age_dx) == ("Female", "SYN", 43)
    assert got.birth_year == 1970
    assert got.histology == "Invasive ductal carcinoma"


def test_stage_iv_without_distant_mets_is_not_de_novo(rows_for, drug_index):
    # GENIE allows stage IV with no distant metastases (locally advanced).
    rows = rows_for("SYN-G04")
    dx = rows.diagnoses[0]
    dx[c.DIAGNOSIS["stage"]] = v.STAGE_IV
    dx[c.DIAGNOSIS["distant_mets_at_dx"]] = v.DMETS_AT_DX_NO
    got = transform_patient(rows, drug_index)
    assert (got.advanced_disease_day, got.de_novo_metastatic) == (None, False)


def test_sequencing_day_is_the_earliest_report(rows_for, drug_index):
    rows = rows_for("SYN-G01")
    later = dict(rows.panel_tests[0])
    later[c.PANEL_TEST["report_day"]] = "900"
    rows.panel_tests.insert(0, later)
    assert transform_patient(rows, drug_index).sequencing_day == 100


def test_non_numeric_tumor_marker_is_reported_and_dropped(rows_for, drug_index):
    rows = rows_for("SYN-G10")
    rows.markers[0][c.TUMOR_MARKER["value"]] = "<2"
    got = transform_patient(rows, drug_index)
    assert got.issues == [Issue("tumor_marker_not_numeric", "CEA")]
    assert len(_of_type(got, "lab")) == 1


# --- QA issues --------------------------------------------------------------


def test_clean_patient_has_no_issues(rows_for, drug_index):
    assert transform_patient(rows_for("SYN-G01"), drug_index).issues == []


def test_undocumented_receptor_wording_is_reported_by_column_and_text(rows_for, drug_index):
    got = transform_patient(rows_for("SYN-G17"), drug_index)
    assert got.issues == [Issue("undocumented_value", "ca_bca_er: Positive (weak)")]
    assert got.subtype["hr"] == "unknown"  # reported, not guessed


def test_unresolved_drug_is_reported(rows_for, drug_index):
    got = transform_patient(rows_for("SYN-G08"), drug_index)
    assert got.issues == [Issue("unresolved_drug", "unresolved:toremifene")]


def test_regimen_starting_after_death_is_reported_and_still_emitted(rows_for, drug_index):
    # A source error. The patient is kept; the line's outcome is settled later.
    got = transform_patient(rows_for("SYN-G12"), drug_index)
    assert got.issues == [Issue("regimen_after_death", "regimen 1")]
    assert [e.day for e in _of_type(got, "treatment_start")] == [500]


# --- malformed input --------------------------------------------------------


def test_non_numeric_day_raises(rows_for, drug_index):
    rows = rows_for("SYN-G01")
    rows.scans[0][c.IMAGING["scan_day"]] = "soon"
    with pytest.raises(ValueError, match="dx_scan_days"):
        transform_patient(rows, drug_index)


def test_no_diagnosis_row_raises(rows_for, drug_index):
    rows = rows_for("SYN-G01")
    rows.diagnoses.clear()
    with pytest.raises(ValueError):
        transform_patient(rows, drug_index)
