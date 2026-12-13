"""Write synthetic patients' genomic calls as GENIE-shaped genomic files.

The genomic half of the synthetic generator (synthetic.py writes the
clinical CSVs and calls write_files here). Four tab-separated files, in
cBioPortal format: mutations, copy number (CNA), fusions, and panel
coverage. Made up, like everything synthetic: never read as evidence.

A row is a dict of source column name -> cell text; a blank cell is "".
"""

import csv
from pathlib import Path

from kaplora.genie import columns as c
from kaplora.genie.records import Row, SampleCalls
from kaplora.genie.synthetic_truth import TruthPatient

# The CNA header also gets one column per sample with calls when written.
HEADERS: dict[str, list[str]] = {
    "mutations": list(c.MUTATION.values()),
    "cna": list(c.CNA.values()),
    "fusions": list(c.FUSION.values()),
    "panel_coverage": list(c.PANEL_COVERAGE.values()),
}

SYNTHETIC_PANEL = "SYNPANEL"  # no "SYN-": QA tests look for record ids by that prefix

# Genes SYNPANEL covers. KMT2C is left off on purpose: SYN-G03 carries a KMT2C
# mutation, so the off-panel QA check has something to find. CCDC170 is off
# too, as on real panels: the ESR1-CCDC170 fusion is found through ESR1.
SYNTHETIC_PANEL_GENES: tuple[str, ...] = (
    "AKT1", "BRCA1", "BRCA2", "CCND1", "CDH1", "ERBB2", "ESR1", "FGFR1", "GATA3",
    "MAP3K1", "NF1", "PIK3CA", "PTEN", "RB1", "TP53",
)


def panel_coverage_rows() -> list[Row]:
    """Two regions per covered gene, plus an excluded region and an
    intergenic one, as the real file has."""
    p = c.PANEL_COVERAGE
    rows = [
        {p["panel_id"]: SYNTHETIC_PANEL, p["gene"]: gene, p["included"]: "TRUE"}
        for gene in SYNTHETIC_PANEL_GENES for _ in range(2)
    ]
    rows.append({p["panel_id"]: SYNTHETIC_PANEL, p["gene"]: "KMT2C", p["included"]: "FALSE"})
    rows.append({p["panel_id"]: SYNTHETIC_PANEL, p["gene"]: "", p["included"]: "TRUE"})
    return rows


def mutation_rows(p: TruthPatient) -> list[Row]:
    m = c.MUTATION
    return [
        {m["sample_id"]: p.sample_id(i), m["gene"]: mut.gene,
         m["variant_class"]: mut.variant_class, m["protein_change"]: mut.protein_change}
        for i, s in enumerate(p.samples) for mut in s.mutations
    ]


def fusion_rows(p: TruthPatient) -> list[Row]:
    f = c.FUSION
    return [
        {f["sample_id"]: p.sample_id(i), f["gene"]: fus.gene, f["fusion"]: fus.fusion}
        for i, s in enumerate(p.samples) for fus in s.fusions
    ]


def cna_table(patients: list[TruthPatient]) -> list[list[str]]:
    """The CNA file as rows of cells, header first. Only samples with copy
    number calls get a column; a gene a sample does not name is "0" there."""
    calls = {
        p.sample_id(i): dict(s.copy_number)
        for p in patients for i, s in enumerate(p.samples) if s.copy_number
    }
    genes = list(dict.fromkeys(gene for by_gene in calls.values() for gene in by_gene))
    table = [list(HEADERS["cna"]) + list(calls)]
    table += [[gene] + [by_gene.get(gene, "0") for by_gene in calls.values()] for gene in genes]
    return table


def sample_calls(p: TruthPatient) -> dict[str, SampleCalls]:
    """The genomic calls the reader attaches to this patient: samples with a
    panel-test row and at least one call. Copy number is as written for the
    sample, without the "0" cells cna_table adds for other samples' genes."""
    mutations, fusions = mutation_rows(p), fusion_rows(p)
    out = {}
    for i, s in enumerate(p.samples):
        sample_id = p.sample_id(i)
        found = SampleCalls(
            [r for r in mutations if r[c.MUTATION["sample_id"]] == sample_id],
            list(s.copy_number),
            [r for r in fusions if r[c.FUSION["sample_id"]] == sample_id],
        )
        if s.in_panel_file and (found.mutations or found.copy_number or found.fusions):
            out[sample_id] = found
    return out


def _table(file_key: str, patients: list[TruthPatient]) -> list[list[str]]:
    """One file's rows of cells, header first."""
    if file_key == "cna":
        return cna_table(patients)
    columns = HEADERS[file_key]
    if file_key == "panel_coverage":
        rows = panel_coverage_rows()
    else:
        build = mutation_rows if file_key == "mutations" else fusion_rows
        rows = [row for p in patients for row in build(p)]
    return [list(columns)] + [[row[col] for col in columns] for row in rows]


def write_files(patients: list[TruthPatient], out_dir: Path) -> None:
    """The four genomic files into out_dir, tab-separated as cBioPortal writes them."""
    for file_key in HEADERS:
        with (out_dir / c.FILES[file_key]).open("w", newline="") as handle:
            csv.writer(handle, delimiter="\t", lineterminator="\n").writerows(_table(file_key, patients))
