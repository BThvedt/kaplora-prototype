"""Tests for kaplora.genie.synthetic_cases: the cases agree with the rules
and with GENIE's documented wording."""

import pytest

from kaplora import diseases
from kaplora.genie import values as v
from kaplora.genie import synthetic
from kaplora.genie.read import read_cohort
from kaplora.genie.synthetic_cases import CASES
from kaplora.genie.transform import Loaded, transform_patient

RECEPTOR_FIELDS = ("er", "pr", "her2_ihc", "her2_ish", "her2_summary")
# The one case that carries undocumented wording on purpose.
UNDOCUMENTED_ON_PURPOSE = {"SYN-G17": {"er"}}


@pytest.mark.parametrize("patient", CASES, ids=lambda p: p.record_id)
def test_receptor_wording_is_documented(patient):
    undocumented = {
        name for name in RECEPTOR_FIELDS
        if getattr(patient, name) not in v.DOCUMENTED_VALUES[name]
    }
    assert undocumented == UNDOCUMENTED_ON_PURPOSE.get(patient.record_id, set())


@pytest.mark.parametrize("patient", CASES, ids=lambda p: p.record_id)
def test_expected_subtype_matches_the_rule(patient):
    # The expectation was written by hand; the rule must reach it on its own.
    subtype = diseases.get("breast").derive_subtype(
        patient.er, patient.pr, patient.her2_ihc, patient.her2_ish, patient.her2_summary
    )
    if patient.expect_hr is not None:
        assert subtype["hr"] == patient.expect_hr
    if patient.expect_her2 is not None:
        assert subtype["her2"] == patient.expect_her2


def test_every_case_says_why_it_exists():
    assert all(patient.why for patient in CASES)


# --- Genomic samples: what the ETL makes of each, from the written files. ---

SAMPLES = [(p, i) for p in CASES for i, s in enumerate(p.samples) if s.why]


@pytest.fixture(scope="module")
def genomic_by_sample(tmp_path_factory, drug_index):
    data_dir = tmp_path_factory.mktemp("genie")
    synthetic.write_files(CASES, data_dir)
    patients, read_issues = read_cohort(data_dir)
    events = {}
    for rows in patients:
        loaded = transform_patient(rows, drug_index)
        if isinstance(loaded, Loaded):
            for e in loaded.events:
                if e.event_type == "genomic":
                    events[e.attributes["sample_id"]] = e
    return events, read_issues


@pytest.mark.parametrize("patient, position", SAMPLES, ids=lambda x: getattr(x, "record_id", str(x)))
def test_sample_becomes_the_expected_event(genomic_by_sample, patient, position):
    events, _ = genomic_by_sample
    sample = patient.samples[position]
    event = events.get(patient.sample_id(position))
    if not sample.in_panel_file or sample.report_day is None:
        # No panel-test row, or no report day: the result cannot be placed in time.
        assert event is None
        return
    assert event.day == sample.report_day  # known from the report day, not the specimen day
    assert event.attributes.get("specimen_day") == sample.specimen_day
    assert event.attributes["sample_type"] == sample.sample_type
    got = tuple(f"{a['gene']} {a['kind']}" for a in event.attributes["alterations"])
    assert got == sample.expect_alterations


def test_unplaceable_sample_is_counted_by_the_reader(genomic_by_sample):
    _, read_issues = genomic_by_sample
    assert [(i.kind, i.detail) for i in read_issues] == [("genomic_sample_without_panel_test", "mutations")]
