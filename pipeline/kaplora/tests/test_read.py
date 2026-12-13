"""Tests for kaplora.genie.read: the clinical CSV files and the genomic
files -> rows grouped by patient."""

import pytest

from kaplora.genie import columns as c
from kaplora.genie import synthetic
from kaplora.genie.read import REQUIRED_COLUMNS, read_cohort, read_panel_genes, read_patient_rows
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


# --- Genomic files: tab-separated, keyed by sample id. ---

def write_tsv(data_dir, file_key: str, lines: list[str]) -> None:
    (data_dir / c.FILES[file_key]).write_text("\n".join(lines) + "\n")


def by_id(data_dir):
    return {p.patient[c.PATIENT["record_id"]]: p for p in read_patient_rows(data_dir)}


def test_mutations_go_to_the_patient_whose_panel_test_names_the_sample(data_dir):
    write_tsv(data_dir, "mutations", [
        "#version 2.4",  # MAF version header: skipped
        "Hugo_Symbol\tTumor_Sample_Barcode\tVariant_Classification\tHGVSp_Short\tt_alt_count",
        "PIK3CA\tSYN-G01-S1\tMissense_Mutation\tp.H1047R\t40",
    ])
    patients = by_id(data_dir)
    [row] = patients["SYN-G01"].genomic["SYN-G01-S1"].mutations
    assert (row["Hugo_Symbol"], row["HGVSp_Short"], row["t_alt_count"]) == ("PIK3CA", "p.H1047R", "40")
    assert patients["SYN-G07"].genomic == {}  # sequenced, no calls in the files


def test_cna_is_turned_into_gene_cell_pairs_per_sample(data_dir):
    write_tsv(data_dir, "cna", [
        "Hugo_Symbol\tSYN-G01-S1\tSYN-G07-S1",
        "ERBB2\t2\t0",
        "PTEN\tNA\t-2",
    ])
    patients = by_id(data_dir)
    assert patients["SYN-G01"].genomic["SYN-G01-S1"].copy_number == [("ERBB2", "2"), ("PTEN", "NA")]
    assert patients["SYN-G07"].genomic["SYN-G07-S1"].copy_number == [("ERBB2", "0"), ("PTEN", "-2")]


def test_fusions_go_to_their_sample(data_dir):
    write_tsv(data_dir, "fusions", [
        "Hugo_Symbol\tTumor_Sample_Barcode\tFusion",
        "ESR1\tSYN-G01-S1\tESR1-CCDC170 fusion",
    ])
    [row] = by_id(data_dir)["SYN-G01"].genomic["SYN-G01-S1"].fusions
    assert row["Fusion"] == "ESR1-CCDC170 fusion"


def test_sample_without_a_panel_test_is_left_out_and_counted_per_file(data_dir):
    # Without a panel-test row the sample has no patient and no report day.
    write_tsv(data_dir, "mutations", [
        "Hugo_Symbol\tTumor_Sample_Barcode\tVariant_Classification\tHGVSp_Short",
        "ESR1\tSYN-ORPHAN-S1\tMissense_Mutation\tp.D538G",
    ])
    write_tsv(data_dir, "cna", ["Hugo_Symbol\tSYN-ORPHAN-S1", "ERBB2\t0"])
    patients, issues = read_cohort(data_dir)
    assert all("SYN-ORPHAN-S1" not in p.genomic for p in patients)
    assert sorted((i.kind, i.detail) for i in issues) == [
        ("genomic_sample_without_panel_test", "cna"),
        ("genomic_sample_without_panel_test", "mutations"),
    ]


def test_synthetic_files_leave_out_only_the_unplaceable_sample(data_dir):
    # SYN-G08's second sample has calls but no panel-test row, on purpose.
    patients, issues = read_cohort(data_dir)
    assert [(i.kind, i.detail) for i in issues] == [("genomic_sample_without_panel_test", "mutations")]
    g08 = next(p for p in patients if p.patient[c.PATIENT["record_id"]] == "SYN-G08")
    assert list(g08.genomic) == []


def test_missing_genomic_file_names_the_file(data_dir):
    # No genomic files would make every empty alterations list a false "nothing found".
    (data_dir / c.FILES["fusions"]).unlink()
    with pytest.raises(FileNotFoundError, match="data_fusions.txt"):
        read_patient_rows(data_dir)


def test_missing_genomic_column_names_the_file_and_column(data_dir):
    write_tsv(data_dir, "mutations", ["Hugo_Symbol\tTumor_Sample_Barcode\tHGVSp_Short"])
    with pytest.raises(ValueError, match=r"data_mutations_extended.txt.*Variant_Classification"):
        read_patient_rows(data_dir)


def test_panel_coverage_is_read_as_genes_per_panel(data_dir):
    genes = read_panel_genes(data_dir)
    assert list(genes) == ["SYNPANEL"]
    assert "ESR1" in genes["SYNPANEL"] and "KMT2C" not in genes["SYNPANEL"]  # KMT2C's region is excluded


def test_missing_panel_coverage_names_the_file(data_dir):
    # Without coverage, "not found" could not be told from "not tested".
    (data_dir / c.FILES["panel_coverage"]).unlink()
    with pytest.raises(FileNotFoundError, match="genomic_information.txt"):
        read_panel_genes(data_dir)
