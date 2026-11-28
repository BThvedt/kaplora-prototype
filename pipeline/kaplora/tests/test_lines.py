import pytest
from kaplora.timeline import Event
from kaplora.rules.lines import assign_lines, LINE_RULE_VERSION


def ev(t, day, **attrs):
    return Event(t, day, attrs)


@pytest.fixture
def syn_001():
    return [
        ev("treatment_start", 30,  drug_id="anastrozole", regimen="adj1"),
        ev("treatment_end",   380, drug_id="anastrozole", regimen="adj1"),
        ev("metastasis",      400, site="bone"),
        ev("treatment_start", 410, drug_id="letrozole",   regimen="r1"),
        ev("treatment_start", 410, drug_id="palbociclib", regimen="r1"),
        ev("assessment",      500, source="imaging", progressing=False),
        ev("assessment",      600, source="imaging", progressing=True),
        ev("treatment_end",   605, drug_id="letrozole",   regimen="r1"),
        ev("treatment_end",   605, drug_id="palbociclib", regimen="r1"),
    ]


def test_version_constant_exists():
    assert LINE_RULE_VERSION == "lot-v1"


def test_syn_001_has_adjuvant_and_one_metastatic_line(syn_001):
    lines = assign_lines(syn_001, advanced_disease_day=400)
    assert [(l.line_no, l.setting) for l in lines] == [(0, "adjuvant"), (1, "metastatic")]
    assert lines[0].drug_ids == ["anastrozole"]
    assert lines[1].drug_ids == ["letrozole", "palbociclib"]
    assert (lines[1].start_day, lines[1].end_day) == (410, 605)


def test_new_regimen_after_progression_starts_new_line(syn_001):
    events = syn_001 + [ev("treatment_start", 620, drug_id="fulvestrant", regimen="r2")]
    lines = assign_lines(events, advanced_disease_day=400)
    assert [l.line_no for l in lines] == [0, 1, 2]
    assert lines[2].drug_ids == ["fulvestrant"]


def test_regimen_change_without_progression_merges():
    events = [
        ev("treatment_start", 0,  drug_id="letrozole",   regimen="r1"),
        ev("treatment_start", 0,  drug_id="palbociclib", regimen="r1"),
        ev("treatment_end",   90, drug_id="palbociclib", regimen="r1"),
        ev("treatment_start", 95, drug_id="ribociclib",  regimen="r2"),  # toxicity swap, no progression
    ]
    lines = assign_lines(events, advanced_disease_day=0)
    assert len(lines) == 1
    assert lines[0].drug_ids == ["letrozole", "palbociclib", "ribociclib"]
    assert lines[0].regimen_ids == ["r1", "r2"]


def test_ongoing_regimen_has_no_end_day():
    events = [ev("treatment_start", 0, drug_id="letrozole", regimen="r1")]
    lines = assign_lines(events, advanced_disease_day=0)
    assert lines[0].end_day is None


def test_never_metastatic_patient_is_all_adjuvant():
    events = [ev("treatment_start", 10, drug_id="anastrozole", regimen="adj1")]
    lines = assign_lines(events, advanced_disease_day=None)
    assert [(l.line_no, l.setting) for l in lines] == [(0, "adjuvant")]

def test_progression_on_new_regimen_start_day_starts_new_line():
    events = [
        ev("treatment_start", 0,   drug_id="letrozole",   regimen="r1"),
        ev("assessment",      100, source="imaging", progressing=True),
        ev("treatment_start", 100, drug_id="fulvestrant", regimen="r2"),  # same day as progression
    ]
    lines = assign_lines(events, advanced_disease_day=0)
    assert [l.line_no for l in lines] == [1, 2]


def test_progression_on_current_line_start_day_does_not_count():
    events = [
        ev("assessment",      0,  source="imaging", progressing=True),  # baseline scan, same day as start
        ev("treatment_start", 0,  drug_id="letrozole",   regimen="r1"),
        ev("treatment_start", 50, drug_id="palbociclib", regimen="r2"),  # added, no new progression
    ]
    lines = assign_lines(events, advanced_disease_day=0)
    assert len(lines) == 1


def test_merge_keeps_open_end_when_one_regimen_is_ongoing():
    events = [
        ev("treatment_start", 0,  drug_id="letrozole",   regimen="r1"),
        ev("treatment_end",   90, drug_id="letrozole",   regimen="r1"),
        ev("treatment_start", 30, drug_id="palbociclib", regimen="r2"),  # still ongoing
    ]
    lines = assign_lines(events, advanced_disease_day=0)
    assert lines[0].end_day is None


def test_multiple_adjuvant_regimens_merge_into_line_zero():
    events = [
        ev("treatment_start", 10,  drug_id="docetaxel",   regimen="adj1"),
        ev("treatment_end",   100, drug_id="docetaxel",   regimen="adj1"),
        ev("treatment_start", 120, drug_id="anastrozole", regimen="adj2"),
    ]
    lines = assign_lines(events, advanced_disease_day=500)
    assert len(lines) == 1
    assert lines[0].line_no == 0
    assert lines[0].drug_ids == ["docetaxel", "anastrozole"]


def test_missing_regimen_attribute_raises():
    with pytest.raises(ValueError):
        assign_lines([ev("treatment_start", 0, drug_id="letrozole")], advanced_disease_day=0)