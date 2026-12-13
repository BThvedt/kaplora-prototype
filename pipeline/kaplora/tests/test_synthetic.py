"""Tests for kaplora.genie.synthetic: truth patients -> GENIE-shaped rows.

Rows are dicts of source column name -> cell text; a blank cell is "".
Column names are looked up through columns.py, as the ETL will do.
"""

import pytest

from kaplora.genie import columns as c
from kaplora.genie import synthetic as s
from kaplora.genie import values as v
from kaplora.genie.synthetic_cases import CASES
from kaplora.genie.synthetic_truth import Drug, Met, Regimen, TruthPatient

BY_ID = {p.record_id: p for p in CASES}
WRITTEN = ("patient", "diagnosis", "regimen", "imaging", "med_onc", "tumor_marker", "panel_test")


def test_case_ids_are_unique_and_marked_synthetic():
    assert len(BY_ID) == len(CASES)
    assert all(record_id.startswith("SYN-") for record_id in BY_ID)


@pytest.mark.parametrize("file_key", WRITTEN)
def test_every_row_has_exactly_the_header_columns(file_key):
    header = s.header(file_key)
    assert len(header) == len(set(header))
    for patient in CASES:
        for row in s.rows(file_key, patient):
            assert list(row) == header, patient.record_id


def test_death_and_last_alive_are_written_from_birth():
    # GENIE gives these two from date of birth; diagnosis was day 16000 of life.
    row = s.rows("patient", BY_ID["SYN-G16"])[0]
    assert row[c.PATIENT["death_day_from_birth"]] == "16260"
    assert row[c.PATIENT["last_alive_day_from_birth"]] == "16260"


def test_living_patient_has_blank_death():
    row = s.rows("patient", BY_ID["SYN-G01"])[0]
    assert row[c.PATIENT["death_day_from_birth"]] == ""
    assert row[c.PATIENT["last_alive_day_from_birth"]] == "17500"


def test_missing_diagnosis_day_is_a_blank_cell():
    patient = BY_ID["SYN-G14"]
    assert s.rows("diagnosis", patient)[0][c.DIAGNOSIS["diagnosis_day_from_birth"]] == ""
    # Without a diagnosis day there is no way to place last-alive on the birth scale.
    assert s.rows("patient", patient)[0][c.PATIENT["last_alive_day_from_birth"]] == ""


def test_receptor_cells_carry_source_wording():
    row = s.rows("diagnosis", BY_ID["SYN-G02"])[0]
    assert row[c.DIAGNOSIS["er"]] == "Positive/elevated"
    assert row[c.DIAGNOSIS["her2_ihc"]] == "Score of 2+"
    assert row[c.DIAGNOSIS["her2_ish"]] == "Negative not amplified"


def _site(row: dict[str, str], site: str) -> tuple[str, str]:
    return (
        row[c.DIAGNOSIS_PER_SITE["site_flag"].format(site=site)],
        row[c.DIAGNOSIS_PER_SITE["site_day"].format(site=site)],
    )


def test_stage_iv_sites_at_diagnosis():
    row = s.rows("diagnosis", BY_ID["SYN-G02"])[0]
    assert row[c.DIAGNOSIS["distant_mets_at_dx"]] == v.DMETS_AT_DX_YES
    assert _site(row, "bone") == ("1", "0")
    assert _site(row, "liver") == ("1", "0")
    assert _site(row, "pulmonary") == ("0", "")
    # dx_to_dmets_days is filled for stage I-III only.
    assert row[c.DIAGNOSIS["first_distant_met_day"]] == ""


def test_stage_ii_relapse():
    row = s.rows("diagnosis", BY_ID["SYN-G01"])[0]
    assert row[c.DIAGNOSIS["distant_mets_at_dx"]] == ""  # filled for stage IV only
    assert row[c.DIAGNOSIS["first_distant_met_day"]] == "700"
    assert _site(row, "bone") == ("1", "700")


def test_never_metastatic():
    row = s.rows("diagnosis", BY_ID["SYN-G03"])[0]
    assert row[c.DIAGNOSIS["first_distant_met_day"]] == ""
    assert all(_site(row, site) == ("0", "") for site in c.MET_SITES)


def _stage_ii(**changes: object) -> TruthPatient:
    """A minimal stage II patient for generator tests that need a missing day."""
    fields: dict[str, object] = dict(
        dx_day_from_birth=16000, stage=v.STAGE_II, er=v.RECEPTOR_POSITIVE, pr=v.RECEPTOR_POSITIVE,
        her2_ihc=v.IHC_1, her2_ish=v.ISH_NOT_DOCUMENTED, her2_summary=v.HER2_SUMMARY_NEGATIVE,
        last_alive_day=1500,
    )
    return TruthPatient("SYN-T01", "generator test", **{**fields, **changes})


def test_met_site_without_a_day_is_flagged_present_with_a_blank_day():
    # GENIE can record that a site was involved without saying when.
    row = s.rows("diagnosis", _stage_ii(mets=(Met("bone", 700), Met("liver", None))))[0]
    assert _site(row, "liver") == ("1", "")
    assert _site(row, "bone") == ("1", "700")
    # The first distant met day comes from the sites whose day is known.
    assert row[c.DIAGNOSIS["first_distant_met_day"]] == "700"


def test_drug_without_a_start_day_has_a_blank_start_cell():
    regimen = Regimen(1, (Drug("Letrozole(CGS 20267,Femara)", 20, 300),
                          Drug("Palbociclib(Ibrance,PD0332991)", None, 300)))
    row = s.rows("regimen", _stage_ii(regimens=(regimen,)))[0]
    assert _drug(row, 2, "drug_start_day") == ""
    assert _drug(row, 2, "drug_end_day") == "300"
    # The regimen start comes from the drugs whose start is known.
    assert row[c.REGIMEN["regimen_start_day"]] == "20"


def test_single_index_cancer_is_one_row_with_seq_zero():
    rows = s.rows("diagnosis", BY_ID["SYN-G01"])
    assert [r[c.DIAGNOSIS["cancer_seq"]] for r in rows] == ["0"]


def test_two_index_cancers_are_two_rows():
    # ca_seq is 0 for an only cancer, 1 and 2 for the first and second of two.
    patient = BY_ID["SYN-G13"]
    rows = s.rows("diagnosis", patient)
    assert [r[c.DIAGNOSIS["cancer_seq"]] for r in rows] == ["1", "2"]
    assert s.rows("patient", patient)[0][c.PATIENT["index_cancer_count"]] == "2"


def _drug(row: dict[str, str], slot: int, key: str) -> str:
    return row[c.REGIMEN_PER_DRUG[key].format(slot=slot)]


def test_two_drug_regimen_is_one_row_with_two_slots():
    rows = s.rows("regimen", BY_ID["SYN-G02"])
    assert len(rows) == 1
    row = rows[0]
    assert _drug(row, 1, "drug_name") == "Letrozole(CGS 20267,Femara)"
    assert _drug(row, 2, "drug_name") == "Palbociclib(Ibrance,PD0332991)"
    assert _drug(row, 3, "drug_name") == ""
    assert _drug(row, 1, "drug_start_day") == "20"
    assert row[c.REGIMEN["regimen_start_day"]] == "20"


def test_ongoing_drug_has_blank_end_and_is_not_discontinued():
    row = s.rows("regimen", BY_ID["SYN-G02"])[0]
    assert _drug(row, 1, "drug_end_day") == ""
    assert row[c.REGIMEN["regimen_end_day"]] == ""
    assert row[c.REGIMEN["discontinued"]] == v.DISCONTINUED_NO


def test_finished_regimen_has_end_days_and_is_discontinued():
    row = s.rows("regimen", BY_ID["SYN-G01"])[0]
    assert _drug(row, 1, "drug_end_day") == "700"
    assert _drug(row, 1, "drug_end_or_last_given_day") == "700"
    assert row[c.REGIMEN["regimen_end_day"]] == "700"
    assert row[c.REGIMEN["discontinued"]] == v.DISCONTINUED_YES


def test_investigational_drug_is_masked_with_end_equal_to_start():
    row = s.rows("regimen", BY_ID["SYN-G07"])[1]
    assert row[c.REGIMEN["regimen_number"]] == "2"
    assert _drug(row, 1, "drug_name") == "Investigational Drug"
    assert _drug(row, 1, "drug_start_day") == _drug(row, 1, "drug_end_day") == "420"


def test_imaging_and_med_onc_rows_are_separate_files():
    patient = BY_ID["SYN-G10"]
    scans = s.rows("imaging", patient)
    visits = s.rows("med_onc", patient)
    assert [(r[c.IMAGING["scan_day"]], r[c.IMAGING["status"]]) for r in scans] == [
        ("300", "Stable/No change"),
        ("400", "Progressing/Worsening/Enlarging"),
    ]
    assert [(r[c.MED_ONC["visit_day"]], r[c.MED_ONC["status"]]) for r in visits] == [
        ("300", "Progressing/Worsening/Enlarging"),
    ]


def test_tumor_marker_rows():
    rows = s.rows("tumor_marker", BY_ID["SYN-G10"])
    t = c.TUMOR_MARKER
    assert [(r[t["collection_day"]], r[t["marker"]], r[t["value"]], r[t["unit"]]) for r in rows] == [
        ("5", "CEA", "8.0", "ng/mL"),
        ("20", "CEA", "6.0", "ng/mL"),
    ]


def test_panel_test_row_carries_the_report_day():
    (row,) = s.rows("panel_test", BY_ID["SYN-G01"])
    assert row[c.PANEL_TEST["report_day"]] == "100"
    assert row[c.PANEL_TEST["sample_type"]] == "Primary tumor"


def test_patient_without_a_report_has_no_panel_test_row():
    assert s.rows("panel_test", BY_ID["SYN-G04"]) == []


def test_rows_for_an_unwritten_file_raises():
    with pytest.raises(ValueError):
        s.rows("pathology", CASES[0])


def test_write_files_names_headers_and_row_counts(tmp_path):
    s.write_files(CASES, tmp_path)
    for file_key in WRITTEN:
        lines = (tmp_path / c.FILES[file_key]).read_text().splitlines()
        assert lines[0].split(",") == s.header(file_key)
    patient_lines = (tmp_path / c.FILES["patient"]).read_text().splitlines()
    assert len(patient_lines) == 1 + len(CASES)


def test_write_files_is_repeatable(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    s.write_files(CASES, first)
    s.write_files(CASES, second)
    for file_key in WRITTEN:
        name = c.FILES[file_key]
        assert (first / name).read_bytes() == (second / name).read_bytes()


def test_one_panel_test_row_per_sample_with_its_days_and_type():
    # SYN-G21: a primary at day 100, then a metastasis biopsied at relapse.
    rows = s.rows("panel_test", BY_ID["SYN-G21"])
    t = c.PANEL_TEST
    assert [(r[t["sample_id"]], r[t["report_day"]], r[t["specimen_day"]], r[t["sample_type"]]) for r in rows] == [
        ("SYN-G21-S1", "100", "", "Primary tumor"),
        ("SYN-G21-S2", "2615", "2600", "Metastatic recurrence"),
    ]


def test_sample_without_a_panel_test_row_still_has_its_calls_written():
    # SYN-G08's second sample: in the mutation file, not in the panel-test file.
    assert len(s.rows("panel_test", BY_ID["SYN-G08"])) == 1
    assert [r[c.MUTATION["sample_id"]] for r in s.rows("mutations", BY_ID["SYN-G08"])] == ["SYN-G08-S2"]


def test_cna_table_has_a_column_per_sample_with_calls():
    table = s.cna_table(list(CASES))
    assert table[0] == ["Hugo_Symbol", "SYN-G02-S1"]  # the only sample with copy number calls
    assert table[1:] == [["FGFR1", "2"], ["CCND1", "1"], ["RB1", "-2"], ["NF1", "-1.5"]]


def test_cna_is_not_written_per_patient():
    with pytest.raises(ValueError):
        s.rows("cna", CASES[0])


def test_genomic_files_are_tab_separated(tmp_path):
    s.write_files(CASES, tmp_path)
    first = (tmp_path / c.FILES["mutations"]).read_text().splitlines()[0]
    assert first.split("\t") == s.header("mutations")
