"""Database tests for kaplora.genie.load. Need the Compose Postgres; skipped
if it is down.

Everything runs in one transaction that is rolled back, so the dev database
is left exactly as it was. The ontology is loaded inside that transaction
first, so the drug names resolve against the committed ontology/*.csv.
"""

import psycopg
import pytest

from kaplora.genie import synthetic
from kaplora.genie.load import SYNTHETIC_SOURCE, load
from kaplora.genie.synthetic_cases import CASES
from kaplora.ontology.load import DEFAULT_ONTOLOGY_DIR, database_url
from kaplora.ontology.load import load as load_ontology


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    path = tmp_path_factory.mktemp("synthetic_genie")
    synthetic.write_files(CASES, path)
    return path


@pytest.fixture(scope="module")
def conn():
    try:
        connection = psycopg.connect(database_url(), connect_timeout=2)
    except psycopg.OperationalError as exc:
        pytest.skip("GENIE LOAD TESTS NOT RUN: Postgres not reachable. "
                    f"Start it with 'docker compose up -d' and rerun. ({exc})")
    try:
        load_ontology(connection, DEFAULT_ONTOLOGY_DIR)  # does not commit
        yield connection
    finally:
        connection.rollback()
        connection.close()


@pytest.fixture(scope="module")
def dataset_id(conn, data_dir) -> int:
    return load(conn, data_dir, source=SYNTHETIC_SOURCE, release="test")  # does not commit


def _one(conn, sql: str, *params):
    return conn.execute(sql, params).fetchone()


def test_dataset_row_cites_rule_and_ontology_versions(conn, dataset_id):
    source, release, rules, ontology, qa = _one(
        conn,
        "SELECT source, release, rule_versions, ontology_version, qa_report"
        " FROM datasets WHERE dataset_id = %s", dataset_id)
    assert (source, release) == ("synthetic_genie", "test")
    assert rules == {
        "lines": "lot-v1", "endpoints": "rwpfs-v1",
        "subtype": "breast-subtype-v2", "advanced_disease": "adv-v1",
        "decision_points": "dp-v1", "endocrine_resistance": "endo-res-v1",
        "marker_slope": "tm-slope-v1", "menopausal": "meno-v1", "stop_reason": "stop-v1",
        "alterations": "alt-v1",
    }
    assert ontology == _one(conn, "SELECT version FROM ontology_versions WHERE is_current")[0]
    assert (qa["patients_loaded"], qa["patients_skipped"]) == (23, 2)


def test_skipped_patients_are_not_written(conn, dataset_id):
    ids = {r[0] for r in conn.execute(
        "SELECT record_id FROM patients WHERE dataset_id = %s", (dataset_id,))}
    assert len(ids) == 23
    assert not ids & {"SYN-G13", "SYN-G14"}


def test_patient_row(conn, dataset_id):
    row = _one(
        conn,
        "SELECT disease, sex, age_dx, stage_dx, subtype, de_novo_metastatic,"
        " advanced_disease_day, death_day, censor_day"
        " FROM patients WHERE dataset_id = %s AND record_id = 'SYN-G01'", dataset_id)
    assert row == ("breast", "Female", 43, "Stage II", {"hr": "positive", "her2": "low"},
                   False, 700, None, 1500)


def test_birth_year_and_sequencing_day(conn, dataset_id):
    rows = dict((r[0], r[1:]) for r in conn.execute(
        "SELECT record_id, birth_year, sequencing_day FROM patients"
        " WHERE dataset_id = %s AND record_id IN ('SYN-G01', 'SYN-G04')", (dataset_id,)))
    assert rows == {"SYN-G01": (1970, 100), "SYN-G04": (1970, None)}


def test_events_are_written_with_synthetic_provenance(conn, dataset_id):
    counts = dict(conn.execute(
        "SELECT event_type, count(*) FROM events"
        " WHERE dataset_id = %s AND record_id = 'SYN-G01' GROUP BY 1", (dataset_id,)))
    assert counts == {"diagnosis": 1, "biomarker": 3, "metastasis": 1,
                      "treatment_start": 4, "treatment_end": 4, "assessment": 3, "lab": 7,
                      "genomic": 1}  # one panel test: one sample, nothing found yet
    assert {r[0] for r in conn.execute(
        "SELECT DISTINCT provenance FROM events WHERE dataset_id = %s", (dataset_id,))} == {"synthetic"}


def test_lines_carry_all_four_outcomes(conn, dataset_id):
    rows = conn.execute(
        "SELECT line_no, setting, start_day, end_day, drug_ids, regimen_ids,"
        " pfs_i_days, pfs_i_event, pfs_m_days, pfs_m_event,"
        " pfs_i_or_m_days, pfs_i_or_m_event, pfs_i_and_m_days, pfs_i_and_m_event,"
        " next_line_start_day"
        " FROM lines WHERE dataset_id = %s AND record_id = 'SYN-G01' ORDER BY line_no",
        (dataset_id,)).fetchall()
    assert rows == [
        (0, "adjuvant", 30, 700, ["anastrozole"], ["1"],
         None, None, None, None, None, None, None, None, 720),
        (1, "metastatic", 720, 1100, ["letrozole", "palbociclib"], ["2"],
         370, True, 780, False, 370, True, 780, False, 1110),
        (2, "metastatic", 1110, 1400, ["fulvestrant"], ["3"],
         270, True, 390, False, 270, True, 390, False, None),
    ]


def test_lines_carry_their_classes(conn, dataset_id):
    rows = dict(conn.execute(
        "SELECT line_no, class_ids FROM lines"
        " WHERE dataset_id = %s AND record_id = 'SYN-G01'", (dataset_id,)))
    assert rows == {
        0: ["class:aromatase_inhibitor"],
        1: ["class:aromatase_inhibitor", "class:cdk4_6_inhibitor"],
        2: ["class:serd"],
    }


def test_stop_reason_is_written(conn, dataset_id):
    rows = dict(conn.execute(
        "SELECT record_id || '/' || line_no, stop_reason FROM lines WHERE dataset_id = %s"
        " AND record_id IN ('SYN-G01', 'SYN-G15', 'SYN-G16', 'SYN-G02')", (dataset_id,)))
    assert rows == {"SYN-G01/0": "progression", "SYN-G01/1": "progression", "SYN-G01/2": "progression",
                    "SYN-G15/1": None, "SYN-G16/1": "death", "SYN-G02/1": "ongoing"}


def test_decision_points_are_written_for_metastatic_lines(conn, dataset_id):
    assert _one(conn, "SELECT count(*) FROM decision_points WHERE dataset_id = %s", dataset_id)[0] == 21  # SYN-G22..G25 add one each
    row = _one(
        conn,
        "SELECT as_of_day, days_since_advanced, prior_drug_ids, prior_class_ids,"
        " progressed_on_classes, exposures_by_class, prior_line_pfs_days, subtype,"
        " met_sites, visceral, treated_with_drug_ids,"
        " outcome_pfs_i_or_m_days, outcome_pfs_i_or_m_event"
        " FROM decision_points WHERE dataset_id = %s AND record_id = 'SYN-G01' AND line_no = 2",
        dataset_id)
    ai, cdk = "class:aromatase_inhibitor", "class:cdk4_6_inhibitor"
    assert row == (
        1110, 410, ["anastrozole", "letrozole", "palbociclib"], [ai, cdk], [ai, cdk],
        {ai: {"settings": ["adjuvant", "metastatic"], "last_line_no": 1, "progressed_on": True},
         cdk: {"settings": ["metastatic"], "last_line_no": 1, "progressed_on": True}},
        370, {"hr": "positive", "her2": "low", "menopausal": "postmenopausal", "menopausal_basis": "aromatase_inhibitor_without_ovarian_suppression"}, ["bone"], False, ["fulvestrant"], 270, True,
    )


def test_decision_point_disease_features(conn, dataset_id):
    rows = dict(conn.execute(
        "SELECT line_no, disease_features FROM decision_points"
        " WHERE dataset_id = %s AND record_id = 'SYN-G01'", (dataset_id,)))
    assert rows[1]["endocrine_resistance"] == "primary"
    assert rows[2] == {
        "endocrine_resistance": "secondary",
        "endocrine_resistance_basis": "progression_after_6_months_of_metastatic_et",
        "endocrine_resistance_classes": ["class:aromatase_inhibitor"],
    }


def test_metastasis_without_a_day_is_left_out_of_met_sites(conn, dataset_id):
    # SYN-G22: liver is recorded with no day, so only bone is placed in time.
    # Liver is visceral: the visceral flag is understated, which QA makes visible.
    row = _one(
        conn,
        "SELECT met_sites, visceral FROM decision_points"
        " WHERE dataset_id = %s AND record_id = 'SYN-G22' AND line_no = 1", dataset_id)
    assert row == (["bone"], False)


def test_drug_without_a_start_is_left_out_of_the_line(conn, dataset_id):
    # SYN-G23: palbociclib has no start day, so it cannot be placed in a line.
    row = _one(
        conn,
        "SELECT drug_ids FROM lines"
        " WHERE dataset_id = %s AND record_id = 'SYN-G23' AND line_no = 1", dataset_id)
    assert row == (["letrozole"],)


def test_relapse_within_a_year_of_completing_adjuvant_et_is_secondary(conn, dataset_id):
    # SYN-G24: letrozole ended day 1830, relapse day 2000 (rule 3c).
    row = _one(
        conn,
        "SELECT disease_features FROM decision_points"
        " WHERE dataset_id = %s AND record_id = 'SYN-G24' AND line_no = 1", dataset_id)
    assert row[0] == {
        "endocrine_resistance": "secondary",
        "endocrine_resistance_basis": "relapse_within_12_months_of_adjuvant_et",
        "endocrine_resistance_classes": ["class:aromatase_inhibitor"],
    }


def test_tamoxifen_then_aromatase_inhibitor(conn, dataset_id):
    # SYN-G25: a switch without progression is one adjuvant line.
    lines = conn.execute(
        "SELECT line_no, drug_ids FROM lines"
        " WHERE dataset_id = %s AND record_id = 'SYN-G25' ORDER BY line_no", (dataset_id,)).fetchall()
    assert lines == [(0, ["tamoxifen", "anastrozole"]), (1, ["fulvestrant"])]
    # Timing pools both drugs (day 30 to relapse 1200, over 2 years: rule 3b);
    # the classes name only what was being taken on the relapse day.
    row = _one(
        conn,
        "SELECT disease_features FROM decision_points"
        " WHERE dataset_id = %s AND record_id = 'SYN-G25' AND line_no = 1", dataset_id)
    assert row[0] == {
        "endocrine_resistance": "secondary",
        "endocrine_resistance_basis": "relapse_on_adjuvant_et_after_2_years",
        "endocrine_resistance_classes": ["class:aromatase_inhibitor"],
    }


def test_decision_point_subtype_carries_menopausal_status(conn, dataset_id):
    rows = dict(conn.execute(
        "SELECT record_id, subtype FROM decision_points WHERE dataset_id = %s AND line_no = 1"
        " AND record_id IN ('SYN-G18', 'SYN-G19')", (dataset_id,)))
    assert rows["SYN-G18"] == {"hr": "positive", "her2": "low", "menopausal": "postmenopausal",
                               "menopausal_basis": "age_60_or_over"}
    assert rows["SYN-G19"]["menopausal"] == "premenopausal"
    # The patient-level subtype stays receptor-only.
    assert _one(conn, "SELECT subtype FROM patients WHERE dataset_id = %s AND record_id = 'SYN-G18'",
                dataset_id)[0] == {"hr": "positive", "her2": "low"}


def test_decision_point_tm_slope(conn, dataset_id):
    rows = dict(conn.execute(
        "SELECT record_id || '/' || line_no, tm_slope_90d FROM decision_points"
        " WHERE dataset_id = %s AND record_id IN ('SYN-G01', 'SYN-G02', 'SYN-G10')", (dataset_id,)))
    assert rows["SYN-G02/1"] is None
    assert float(rows["SYN-G01/1"]) == pytest.approx(0.3466, abs=1e-4)
    assert float(rows["SYN-G10/1"]) == pytest.approx(-0.5754, abs=1e-4)


def test_decision_point_biomarkers_known(conn, dataset_id):
    (known,) = _one(
        conn,
        "SELECT biomarkers_known FROM decision_points"
        " WHERE dataset_id = %s AND record_id = 'SYN-G02' AND line_no = 1", dataset_id)
    assert known["HER2"]["ihc"] == "Score of 2+"
    assert known["ER"] == {"value": "Positive/elevated", "sample_day": 0, "specimen": "primary"}


def test_undefined_outcome_is_null_in_both_columns(conn, dataset_id):
    row = _one(
        conn,
        "SELECT pfs_i_or_m_days, pfs_i_or_m_event FROM lines"
        " WHERE dataset_id = %s AND record_id = 'SYN-G11' AND line_no = 1", dataset_id)
    assert row == (None, None)


def test_milestone_query(conn, dataset_id):
    # docs/roadmap.md: HR+/HER2-low metastatic patients with >= 2 lines and
    # their line-level PFS, against a pinned dataset_id.
    rows = conn.execute(
        "SELECT l.record_id, l.line_no, l.pfs_i_or_m_days, l.pfs_i_or_m_event"
        " FROM lines l JOIN patients p USING (dataset_id, record_id)"
        " WHERE l.dataset_id = %s AND l.line_no >= 1"
        "   AND p.subtype @> '{\"hr\": \"positive\", \"her2\": \"low\"}'"
        "   AND (SELECT count(*) FROM lines m WHERE m.dataset_id = l.dataset_id"
        "        AND m.record_id = l.record_id AND m.line_no >= 1) >= 2"
        " ORDER BY 1, 2", (dataset_id,)).fetchall()
    assert rows == [
        ("SYN-G01", 1, 370, True), ("SYN-G01", 2, 270, True),
        ("SYN-G07", 1, 390, True),  # progression day 410, line start day 20
        ("SYN-G07", 2, 1080, False),  # trial drug from day 420, censored at day 1500
    ]


def test_reloading_synthetic_data_replaces_the_earlier_load(conn, data_dir, dataset_id):
    again = load(conn, data_dir, source=SYNTHETIC_SOURCE, release="test-reload")
    replaced = load(conn, data_dir, source=SYNTHETIC_SOURCE, release="test-reload")
    assert replaced != again
    assert _one(conn, "SELECT count(*) FROM datasets WHERE release = 'test-reload'")[0] == 1
    assert _one(conn, "SELECT count(*) FROM patients WHERE dataset_id = %s", again)[0] == 0


def test_reloading_a_real_source_is_refused(conn, data_dir, dataset_id):
    # A load is immutable: a new rule version makes a new row, never an overwrite.
    load(conn, data_dir, source="genie_bpc", release="test-refuse")
    with pytest.raises(ValueError, match="already loaded"):
        load(conn, data_dir, source="genie_bpc", release="test-refuse")


def test_decision_point_carries_the_samples_reported_by_then(conn, dataset_id):
    # SYN-G21: fulvestrant on day 2620; the metastasis was reported on day 2615.
    (known,) = _one(
        conn, "SELECT genomic_known FROM decision_points"
        " WHERE dataset_id = %s AND record_id = 'SYN-G21' AND line_no = 1", dataset_id)
    assert [(s["sample_id"], s["report_day"], s["specimen"], len(s["alterations"])) for s in known] == [
        ("SYN-G21-S1", 100, "primary", 0), ("SYN-G21-S2", 2615, "metastatic", 2),
    ]


def test_panels_used_are_written_with_their_genes(conn, dataset_id):
    rows = conn.execute("SELECT panel_id, genes FROM panels WHERE dataset_id = %s", (dataset_id,)).fetchall()
    assert [(panel, "ESR1" in genes, "KMT2C" in genes) for panel, genes in rows] == [("SYNPANEL", True, False)]


def test_not_found_and_not_tested_can_be_told_apart(conn, dataset_id):
    # SYN-G21's primary: ESR1 was on the panel and not found; KMT2C was not tested.
    (on_panel, off_panel) = _one(
        conn, "SELECT 'ESR1' = ANY(p.genes), 'KMT2C' = ANY(p.genes) FROM decision_points d"
        " JOIN panels p ON p.dataset_id = d.dataset_id AND p.panel_id = d.genomic_known->0->>'panel'"
        " WHERE d.dataset_id = %s AND d.record_id = 'SYN-G21'", dataset_id)
    assert (on_panel, off_panel) == (True, False)


def test_off_panel_alteration_is_a_qa_issue(conn, dataset_id):
    (qa,) = _one(conn, "SELECT qa_report FROM datasets WHERE dataset_id = %s", dataset_id)
    assert qa["issues"]["alteration_off_panel"] == {"SYNPANEL: KMT2C": 1}  # SYN-G03
    assert "panel_without_coverage" not in qa["issues"]
    assert qa["panels"] == 1
