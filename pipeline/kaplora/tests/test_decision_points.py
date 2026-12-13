"""Tests for kaplora.decision_points: one row per metastatic line start,
holding what was known that day, the treatment chosen and its outcome.

Some tests start from synthetic patients; the progressed-on rule is tested
with hand-written events so each case shows one thing.
"""

import pytest

from kaplora import diseases
from kaplora.decision_points import PROGRESSED_ON_WINDOW_DAYS, build_decision_points
from kaplora.diseases.breast import VISCERAL_SITES
from kaplora.genie.transform import transform_patient
from kaplora.lines_build import build_lines
from kaplora.ontology.classes import classes_by_drug
from kaplora.ontology.load import DEFAULT_ONTOLOGY_DIR, read_rows
from kaplora.timeline import Event

AI, CDK, MTOR, SERD = (
    "class:aromatase_inhibitor", "class:cdk4_6_inhibitor", "class:mtor_inhibitor", "class:serd",
)
SUBTYPE = {"hr": "positive", "her2": "low"}


@pytest.fixture(scope="module")
def drug_classes() -> dict[str, list[str]]:
    rows = read_rows(DEFAULT_ONTOLOGY_DIR / "edges.csv")
    return classes_by_drug([(r["from_id"], r["to_id"], r["relation"]) for r in rows])


@pytest.fixture
def points_for(rows_for, drug_index, drug_classes):
    def build(record_id: str) -> list:
        p = transform_patient(rows_for(record_id), drug_index)
        lines = build_lines(p.events, p.advanced_disease_day, p.death_day, p.censor_day)
        return build_decision_points(
            p.events, lines, p.advanced_disease_day, p.subtype, drug_classes, VISCERAL_SITES,
            diseases.get(p.disease).decision_features, diseases.get(p.disease).TUMOR_MARKERS,
            diseases.get(p.disease).decision_subtype, p.sex, p.age_dx_days)

    return build


def _regimen(regimen: str, start: int, end: int | None, *drug_ids: str) -> list[Event]:
    events = []
    for drug_id in drug_ids:
        attributes = {"drug_id": drug_id, "regimen": regimen}
        events.append(Event("treatment_start", start, dict(attributes)))
        if end is not None:
            events.append(Event("treatment_end", end, dict(attributes)))
    return events


def _progression(day: int) -> Event:
    return Event("assessment", day, {"source": "imaging", "progressing": True})


def _points(events: list[Event], drug_classes, advanced_day: int = 0) -> list:
    lines = build_lines(events, advanced_day, None, 3000)
    return build_decision_points(events, lines, advanced_day, SUBTYPE, drug_classes, VISCERAL_SITES)


# --- from synthetic patients ------------------------------------------------


def test_one_point_per_metastatic_line_and_none_for_the_adjuvant_line(points_for):
    assert [p.line_no for p in points_for("SYN-G01")] == [1, 2]
    assert points_for("SYN-G03") == []  # never metastatic


def test_first_metastatic_line_after_relapse_on_adjuvant_therapy(points_for):
    # SYN-G01: adjuvant anastrozole days 30-700, bone metastasis day 700,
    # line 1 (letrozole + palbociclib) starts day 720.
    first = points_for("SYN-G01")[0]
    assert (first.as_of_day, first.days_since_advanced) == (720, 20)
    assert first.prior_drug_ids == ["anastrozole"]  # adjuvant drugs count as prior
    assert first.prior_class_ids == [AI]
    # Relapse came while still on anastrozole: progressed on it, in the adjuvant setting.
    assert first.progressed_on_classes == [AI]
    assert first.exposures_by_class == {
        AI: {"settings": ["adjuvant"], "last_line_no": 0, "progressed_on": True},
    }
    assert first.prior_line_pfs_days is None  # no earlier metastatic line
    assert first.treated_with_drug_ids == ["letrozole", "palbociclib"]
    assert (first.outcome_days, first.outcome_event) == (370, True)
    # Receptor keys plus menopausal status: adjuvant anastrozole was given alone.
    assert first.subtype == {**SUBTYPE, "menopausal": "postmenopausal", "menopausal_basis": "aromatase_inhibitor_without_ovarian_suppression"}


def test_second_line_sees_both_settings(points_for):
    second = points_for("SYN-G01")[1]
    assert second.prior_drug_ids == ["anastrozole", "letrozole", "palbociclib"]
    assert second.prior_class_ids == [AI, CDK]
    assert second.progressed_on_classes == [AI, CDK]
    assert second.exposures_by_class == {
        AI: {"settings": ["adjuvant", "metastatic"], "last_line_no": 1, "progressed_on": True},
        CDK: {"settings": ["metastatic"], "last_line_no": 1, "progressed_on": True},
    }
    assert second.prior_line_pfs_days == 370
    assert second.treated_with_drug_ids == ["fulvestrant"]


def test_metastatic_sites_and_visceral_flag(points_for):
    (bone_only,) = points_for("SYN-G10")
    assert (bone_only.met_sites, bone_only.visceral) == (["bone"], False)
    (with_liver,) = points_for("SYN-G02")
    assert (with_liver.met_sites, with_liver.visceral) == (["bone", "liver"], True)


def test_biomarkers_known_carry_sample_day_and_specimen(points_for):
    (point,) = points_for("SYN-G02")
    assert point.biomarkers_known["ER"] == {
        "value": "Positive/elevated", "sample_day": 0, "specimen": "primary"}
    assert point.biomarkers_known["HER2"] == {
        "ihc": "Score of 2+", "ish": "Negative not amplified",
        "value": "Negative/normal within normal limits", "sample_day": 0, "specimen": "primary"}


def test_unresolved_and_redacted_drugs_are_prior_drugs_without_classes(points_for):
    # SYN-G07: letrozole, then a masked trial drug.
    second = points_for("SYN-G07")[1]
    assert second.treated_with_drug_ids == ["investigational_redacted"]
    assert second.prior_class_ids == [AI]


def test_undefined_outcome_stays_undefined(points_for):
    (point,) = points_for("SYN-G11")
    assert (point.outcome_days, point.outcome_event) == (None, None)


# --- nothing after the decision day leaks in --------------------------------


def test_later_metastasis_and_later_biomarker_are_not_known(drug_classes):
    events = [
        Event("metastasis", 0, {"site": "bone", "status": "new"}),
        Event("biomarker", 0, {"marker": "ESR1", "specimen": "primary", "value": "wild type"}),
        *_regimen("1", 10, 300, "letrozole"),
        _progression(290),
        Event("metastasis", 295, {"site": "liver", "status": "new"}),
        Event("biomarker", 296, {"marker": "ESR1", "specimen": "ctDNA", "value": "Y537S"}),
        *_regimen("2", 310, None, "fulvestrant"),
    ]
    first, second = _points(events, drug_classes)
    assert (first.met_sites, first.visceral) == (["bone"], False)
    assert first.biomarkers_known["ESR1"]["value"] == "wild type"
    # By the second decision day the liver metastasis and the ctDNA result are known.
    assert (second.met_sites, second.visceral) == (["bone", "liver"], True)
    assert second.biomarkers_known["ESR1"] == {"value": "Y537S", "sample_day": 296, "specimen": "ctDNA"}


def test_no_recorded_sites_leaves_visceral_unknown(drug_classes):
    (point,) = _points(_regimen("1", 10, None, "letrozole"), drug_classes)
    assert (point.met_sites, point.visceral) == ([], None)


# --- progressed on: per drug, not per line ----------------------------------


def test_window_is_thirty_days():
    assert PROGRESSED_ON_WINDOW_DAYS == 30  # placeholder, VERIFY with the advisor


def test_drug_dropped_long_before_progression_was_not_progressed_on(drug_classes):
    # Palbociclib stopped at day 200 (no progression: same line). Progression
    # at day 500 came on letrozole + everolimus.
    events = [
        *_regimen("1", 20, 200, "letrozole", "palbociclib"),
        *_regimen("2", 210, 520, "letrozole", "everolimus"),
        _progression(500),
        *_regimen("3", 530, None, "fulvestrant"),
    ]
    _first, second = _points(events, drug_classes)
    assert second.prior_class_ids == [AI, CDK, MTOR]
    assert second.progressed_on_classes == [AI, MTOR]
    assert second.exposures_by_class[CDK] == {
        "settings": ["metastatic"], "last_line_no": 1, "progressed_on": False}


@pytest.mark.parametrize("stopped_on_day,expected", [
    (470, [AI]),  # stopped exactly 30 days before the progression: still counts
    (469, []),  # 31 days before: does not
])
def test_window_edge(drug_classes, stopped_on_day, expected):
    events = [
        *_regimen("1", 20, stopped_on_day, "letrozole"),
        _progression(500),
        *_regimen("2", 530, None, "fulvestrant"),
    ]
    assert _points(events, drug_classes)[1].progressed_on_classes == expected


def test_drug_with_no_recorded_end_counts_as_still_being_taken(drug_classes):
    events = [*_regimen("1", 20, None, "letrozole"), _progression(500),
              *_regimen("2", 530, None, "fulvestrant")]
    assert _points(events, drug_classes)[1].progressed_on_classes == [AI]


def test_adjuvant_drug_finished_long_before_relapse_was_not_progressed_on(drug_classes):
    # Five years of adjuvant letrozole ending day 1800; relapse at day 2500.
    events = [*_regimen("1", 30, 1800, "letrozole"), *_regimen("2", 2520, None, "fulvestrant")]
    (point,) = _points(events, drug_classes, advanced_day=2500)
    assert point.prior_class_ids == [AI]
    assert point.progressed_on_classes == []
    assert point.exposures_by_class == {
        AI: {"settings": ["adjuvant"], "last_line_no": 0, "progressed_on": False}}


def test_second_top1_payload_adc_sees_the_first(drug_classes):
    events = [*_regimen("1", 20, 300, "sacituzumab_govitecan"), _progression(290),
              *_regimen("2", 310, None, "trastuzumab_deruxtecan")]
    second = _points(events, drug_classes)[1]
    assert second.prior_class_ids == ["payload_class:top1_payload"]
    assert second.progressed_on_classes == ["payload_class:top1_payload"]


# --- disease features (the breast module's hook) ----------------------------


def test_no_hook_means_no_disease_features(drug_classes):
    (point,) = _points(_regimen("1", 10, None, "letrozole"), drug_classes)
    assert point.disease_features == {}


def test_relapse_on_adjuvant_anastrozole_is_primary_resistance_at_line_one(points_for):
    # SYN-G01: anastrozole from day 30, relapse at day 700 while still on it:
    # 670 days, inside the first two years.
    first, second = points_for("SYN-G01")
    assert first.disease_features == {
        "endocrine_resistance": "primary",
        "endocrine_resistance_basis": "relapse_in_first_2_years_of_adjuvant_et",
        "endocrine_resistance_classes": [AI],
    }
    # By line 2 she has progressed on first-line letrozole after 370 days:
    # the most recent evidence wins.
    assert second.disease_features == {
        "endocrine_resistance": "secondary",
        "endocrine_resistance_basis": "progression_after_6_months_of_metastatic_et",
        "endocrine_resistance_classes": [AI],
    }


def test_de_novo_first_line_is_endocrine_naive(points_for):
    (point,) = points_for("SYN-G02")
    assert point.disease_features["endocrine_resistance_basis"] == "endocrine_naive"


def test_hr_negative_patient_is_not_applicable(points_for):
    (point,) = points_for("SYN-G06")
    assert point.disease_features["endocrine_resistance"] == "not_applicable"


def test_the_hook_sees_only_lines_before_the_decision(drug_classes):
    seen = []

    def hook(ctx):
        seen.append([(line.line_no, [c.drug_id for c in line.courses]) for line in ctx.prior_lines])
        return {}

    events = [*_regimen("1", 20, 300, "letrozole"), _progression(290),
              *_regimen("2", 310, None, "fulvestrant")]
    lines = build_lines(events, 0, None, 3000)
    build_decision_points(events, lines, 0, SUBTYPE, drug_classes, VISCERAL_SITES, hook)
    assert seen == [[], [(1, ["letrozole"])]]


# --- tumor-marker trend ------------------------------------------------------


def test_tm_slope_at_each_decision_day(points_for):
    # SYN-G01: CA15-3 doubling every 60 days before both line starts.
    first, second = points_for("SYN-G01")
    assert first.tm_slope_90d == pytest.approx(0.3466, abs=1e-4)
    assert second.tm_slope_90d == pytest.approx(0.3466, abs=1e-4)
    assert (first.tm_slope_reason, second.tm_slope_reason) == (None, None)


def test_falling_cea(points_for):
    # SYN-G10: CEA 8 -> 6 over the 15 days before the line starts.
    (point,) = points_for("SYN-G10")
    assert point.tm_slope_90d == pytest.approx(-0.5754, abs=1e-4)


def test_missing_slope_carries_its_reason(points_for):
    assert [(p.tm_slope_90d, p.tm_slope_reason) for p in points_for("SYN-G02")] == [(None, "one_result")]
    assert [(p.tm_slope_90d, p.tm_slope_reason) for p in points_for("SYN-G16")] == [(None, "no_results")]


def test_no_markers_given_means_no_slope(drug_classes):
    events = [*_regimen("1", 10, None, "letrozole"),
              Event("lab", 0, {"marker": "CA15-3", "value": 10.0, "unit": "U/mL"}),
              Event("lab", 10, {"marker": "CA15-3", "value": 20.0, "unit": "U/mL"})]
    (point,) = _points(events, drug_classes)
    assert (point.tm_slope_90d, point.tm_slope_reason) == (None, "no_results")


# --- menopausal status (breast hook) -----------------------------------------


@pytest.mark.parametrize("record_id,expected", [
    ("SYN-G18", ("postmenopausal", "age_60_or_over")),  # 62 at diagnosis
    ("SYN-G19", ("premenopausal", "ovarian_suppression")),  # adjuvant goserelin ended 20 days before
    ("SYN-G20", ("premenopausal", "age_under_40_no_chemotherapy")),  # 35, de novo
    ("SYN-G21", ("postmenopausal", "aromatase_inhibitor_without_ovarian_suppression")),
    # Starting goserelin at this decision: the current line never counts.
    ("SYN-G09", ("unknown", "no_criterion")),
])
def test_menopausal_status_in_the_decision_point_subtype(points_for, record_id, expected):
    point = points_for(record_id)[0]
    assert (point.subtype["menopausal"], point.subtype["menopausal_basis"]) == expected
    assert point.subtype["hr"] == "positive"  # receptor keys are kept


def test_no_subtype_hook_leaves_the_subtype_as_given(drug_classes):
    (point,) = _points(_regimen("1", 10, None, "letrozole"), drug_classes)
    assert point.subtype == SUBTYPE


# --- genomic_known ----------------------------------------------------------

PIK3CA = {"gene": "PIK3CA", "kind": "mutation", "variant_class": "Missense_Mutation", "protein_change": "p.H1047R"}
ESR1 = {"gene": "ESR1", "kind": "mutation", "variant_class": "Missense_Mutation", "protein_change": "p.D538G"}


def _genomic(report_day: int, sample_id: str, alterations: list[dict],
             specimen: str = "metastatic", specimen_day: int | None = None) -> Event:
    attributes = {"sample_id": sample_id, "specimen": specimen, "sample_type": "Metastatic recurrence",
                  "panel": "SYNPANEL", "alterations": alterations}
    if specimen_day is not None:
        attributes["specimen_day"] = specimen_day
    return Event("genomic", report_day, attributes)


def _two_lines(*genomic: Event) -> list[Event]:
    """De novo; line 1 from day 20, progression on day 480, line 2 from day 500."""
    return [*_regimen("1", 20, 480, "letrozole", "palbociclib"), _progression(480),
            *_regimen("2", 500, None, "fulvestrant"), *genomic]


def test_nothing_reported_is_an_empty_list(drug_classes):
    assert [p.genomic_known for p in _points(_two_lines(), drug_classes)] == [[], []]


def test_sample_carries_its_report_day_and_fields(drug_classes):
    [line1, _] = _points(_two_lines(_genomic(10, "S1", [PIK3CA], "primary", specimen_day=0)), drug_classes)
    assert line1.genomic_known == [{
        "sample_id": "S1", "report_day": 10, "specimen_day": 0, "specimen": "primary",
        "panel": "SYNPANEL", "alterations": [PIK3CA],
    }]


def test_specimen_day_left_out_when_not_recorded(drug_classes):
    [line1, _] = _points(_two_lines(_genomic(10, "S1", [])), drug_classes)
    assert "specimen_day" not in line1.genomic_known[0]


def test_sequenced_with_nothing_found_is_kept(drug_classes):
    # A panel was run and found nothing: different from never sequenced.
    [line1, _] = _points(_two_lines(_genomic(10, "S1", [])), drug_classes)
    assert [(s["sample_id"], s["alterations"]) for s in line1.genomic_known] == [("S1", [])]


@pytest.mark.parametrize("report_day, known_at_line_2", [
    (500, True),  # reported on the decision day: in hand that morning
    (501, False),  # reported the day after: leakage guard
])
def test_report_day_edge(drug_classes, report_day, known_at_line_2):
    [_, line2] = _points(_two_lines(_genomic(report_day, "S2", [ESR1])), drug_classes)
    assert bool(line2.genomic_known) is known_at_line_2


def test_biopsy_before_the_decision_but_reported_after_is_not_known(drug_classes):
    # The oncologist could not act on a result that had not come back.
    [_, line2] = _points(_two_lines(_genomic(530, "S2", [ESR1], specimen_day=470)), drug_classes)
    assert line2.genomic_known == []


def test_every_sample_is_kept_in_report_day_order_not_merged(drug_classes):
    # ESR1 found in the metastasis and absent from the primary: both are kept;
    # which one answers "ESR1 status" is a later rule's call.
    events = _two_lines(_genomic(490, "S2", [ESR1, PIK3CA]), _genomic(10, "S1", [PIK3CA], "primary"))
    [line1, line2] = _points(events, drug_classes)
    assert [s["sample_id"] for s in line1.genomic_known] == ["S1"]
    assert [s["sample_id"] for s in line2.genomic_known] == ["S1", "S2"]


def test_esr1_reported_before_fulvestrant_is_known_at_that_decision(points_for):
    # SYN-G21: primary at day 100 (nothing found); metastasis biopsied at relapse
    # (day 2600), reported day 2615; fulvestrant starts day 2620.
    [point] = points_for("SYN-G21")
    assert [(s["sample_id"], s["report_day"], [a["gene"] for a in s["alterations"]])
            for s in point.genomic_known] == [
        ("SYN-G21-S1", 100, []), ("SYN-G21-S2", 2615, ["ESR1", "PIK3CA"]),
    ]
