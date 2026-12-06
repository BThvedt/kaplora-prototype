"""Tests for kaplora.genie.synthetic_cases: the cases agree with the rules
and with GENIE's documented wording."""

import pytest

from kaplora import diseases
from kaplora.genie import values as v
from kaplora.genie.synthetic_cases import CASES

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
