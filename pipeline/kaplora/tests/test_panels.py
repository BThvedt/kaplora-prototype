"""Tests for kaplora.genie.panels: which genes each sequencing panel covers,
and the QA check that alterations sit on their sample's panel."""

from kaplora.genie import columns as c
from kaplora.genie.panels import off_panel_issues, panel_genes
from kaplora.genie.records import Row
from kaplora.timeline import Event

P = c.PANEL_COVERAGE


def region(panel: str, gene: str, included: str = "TRUE") -> Row:
    return {P["panel_id"]: panel, P["gene"]: gene, P["included"]: included, "Feature_Type": "exon"}


def genomic(panel: str, *alterations: tuple[str, str]) -> Event:
    return Event("genomic", 100, {
        "sample_id": "S1", "specimen": "primary", "sample_type": "Primary tumor", "panel": panel,
        "alterations": [{"gene": gene, "kind": kind} for gene, kind in alterations],
    })


# --- panel_genes ------------------------------------------------------------


def test_genes_per_panel_from_their_regions():
    # A gene has many regions (one per exon): it is covered once.
    rows = [region("PANEL-A", "ESR1"), region("PANEL-A", "ESR1"), region("PANEL-A", "PIK3CA"),
            region("PANEL-B", "TP53")]
    assert panel_genes(rows) == {"PANEL-A": frozenset({"ESR1", "PIK3CA"}), "PANEL-B": frozenset({"TP53"})}


def test_regions_not_included_do_not_cover_their_gene():
    rows = [region("PANEL-A", "ESR1"), region("PANEL-A", "BRCA2", "FALSE")]
    assert panel_genes(rows) == {"PANEL-A": frozenset({"ESR1"})}


def test_one_included_region_is_enough():
    # Some regions of a gene (e.g. introns) may be excluded while its exons are in.
    rows = [region("PANEL-A", "ESR1", "FALSE"), region("PANEL-A", "ESR1", "TRUE")]
    assert panel_genes(rows) == {"PANEL-A": frozenset({"ESR1"})}


def test_included_flag_is_read_case_blind():
    rows = [region("PANEL-A", "ESR1", "True"), region("PANEL-A", "TP53", "true")]
    assert panel_genes(rows) == {"PANEL-A": frozenset({"ESR1", "TP53"})}


def test_region_without_a_gene_is_skipped():
    # Intergenic regions (e.g. probes for copy number) name no gene.
    rows = [region("PANEL-A", "ESR1"), region("PANEL-A", "")]
    assert panel_genes(rows) == {"PANEL-A": frozenset({"ESR1"})}


def test_panel_with_no_included_gene_is_left_out():
    # Its samples then show up as panel_without_coverage, not as "nothing tested".
    assert panel_genes([region("PANEL-A", "ESR1", "FALSE")]) == {}


# --- off_panel_issues -------------------------------------------------------


GENES = {"PANEL-A": frozenset({"ESR1", "PIK3CA", "ERBB2"})}


def test_alterations_on_the_panel_raise_nothing():
    events = [genomic("PANEL-A", ("ESR1", "mutation"), ("ERBB2", "amplification"))]
    assert off_panel_issues(events, GENES) == []


def test_alteration_in_a_gene_off_the_panel_is_an_issue():
    # Should not happen: points at coverage and calls from different releases.
    issues = off_panel_issues([genomic("PANEL-A", ("AKT1", "mutation"))], GENES)
    assert [(i.kind, i.detail) for i in issues] == [("alteration_off_panel", "PANEL-A: AKT1")]


def test_fusion_partner_off_the_panel_is_not_an_issue():
    # A fusion is detected through the gene on the panel; its partner need not be.
    events = [genomic("PANEL-A", ("ESR1", "fusion"), ("CCDC170", "fusion"))]
    assert off_panel_issues(events, GENES) == []


def test_sample_on_a_panel_without_coverage_is_an_issue_once():
    issues = off_panel_issues([genomic("PANEL-Z", ("AKT1", "mutation"), ("TP53", "mutation"))], GENES)
    assert [(i.kind, i.detail) for i in issues] == [("panel_without_coverage", "PANEL-Z")]


def test_other_event_types_are_ignored():
    assert off_panel_issues([Event("lab", 5, {"marker": "CEA", "value": 3.0, "unit": "ng/mL"})], GENES) == []
