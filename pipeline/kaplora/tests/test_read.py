"""Tests for kaplora.genie.read: the CSV files -> rows grouped by patient."""

import pytest

from kaplora.genie import columns as c
from kaplora.genie import synthetic
from kaplora.genie.read import REQUIRED_COLUMNS, read_patient_rows
from kaplora.genie.synthetic_cases import CASES


@pytest.fixture
def data_dir(tmp_path):
    synthetic.write_files(CASES, tmp_path)
    return tmp_path


def test_required_columns_are_what_the_synthetic_files_carry():
    assert {key: set(cols) for key, cols in REQUIRED_COLUMNS.items()} == {
        key: set(synthetic.header(key)) for key in REQUIRED_COLUMNS
    }


def test_one_entry_per_patient_in_patient_file_order(data_dir):
    patients = read_patient_rows(data_dir)
    assert [p.patient[c.PATIENT["record_id"]] for p in patients] == [p.record_id for p in CASES]


def test_rows_are_grouped_under_their_patient(data_dir):
    by_id = {p.patient[c.PATIENT["record_id"]]: p for p in read_patient_rows(data_dir)}
    g01 = by_id["SYN-G01"]
    assert (len(g01.diagnoses), len(g01.regimens), len(g01.scans), len(g01.visits)) == (1, 3, 3, 0)
    assert len(by_id["SYN-G13"].diagnoses) == 2  # two index cancers
    assert len(by_id["SYN-G10"].visits) == 1
    assert (len(g01.markers), len(g01.panel_tests)) == (7, 1)
    assert by_id["SYN-G04"].panel_tests == []


def test_matches_rows_built_in_memory(data_dir, rows_for):
    by_id = {p.patient[c.PATIENT["record_id"]]: p for p in read_patient_rows(data_dir)}
    assert by_id["SYN-G07"] == rows_for("SYN-G07")


def test_extra_columns_are_allowed(data_dir):
    # Real GENIE files have hundreds of columns we do not read.
    path = data_dir / c.FILES["imaging"]
    lines = path.read_text().splitlines()
    path.write_text("\n".join(line + (",extra" if i == 0 else ",x") for i, line in enumerate(lines)) + "\n")
    assert len(read_patient_rows(data_dir)) == len(CASES)


def test_missing_file_names_the_file(data_dir):
    (data_dir / c.FILES["regimen"]).unlink()
    with pytest.raises(FileNotFoundError, match="regimen_cancer_level_dataset.csv"):
        read_patient_rows(data_dir)


def test_missing_column_names_the_file_and_column(data_dir):
    path = data_dir / c.FILES["med_onc"]
    path.write_text(path.read_text().replace("md_ca_status", "md_status"))
    with pytest.raises(ValueError, match=r"med_onc_note_level_dataset.csv.*md_ca_status"):
        read_patient_rows(data_dir)


def test_row_for_a_patient_not_in_the_patient_file_raises(data_dir):
    path = data_dir / c.FILES["patient"]
    lines = path.read_text().splitlines()
    path.write_text("\n".join(line for line in lines if not line.startswith("SYN-G10,")) + "\n")
    with pytest.raises(ValueError, match="not in the patient file"):
        read_patient_rows(data_dir)
