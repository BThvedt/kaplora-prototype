"""Tests for kaplora.genie.synthetic_genomic: truth samples -> GENIE-shaped
genomic files (mutations, CNA, fusions, panel coverage)."""

from kaplora.genie import columns as c
from kaplora.genie import synthetic_genomic as g
from kaplora.genie.synthetic_cases import CASES


def test_cna_table_has_a_column_per_sample_with_calls():
    table = g.cna_table(list(CASES))
    assert table[0] == ["Hugo_Symbol", "SYN-G02-S1"]  # the only sample with copy number calls
    assert table[1:] == [["FGFR1", "2"], ["CCND1", "1"], ["RB1", "-2"], ["NF1", "-1.5"]]


def test_genomic_files_are_tab_separated(tmp_path):
    g.write_files(list(CASES), tmp_path)
    first = (tmp_path / c.FILES["mutations"]).read_text().splitlines()[0]
    assert first.split("\t") == g.HEADERS["mutations"]
