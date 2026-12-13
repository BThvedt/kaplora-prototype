"""Panel coverage rows -> genes per panel, and the off-panel QA check.
Pure: no I/O.

1. A gene is covered by a panel if any of its regions in the coverage file
   has includeInPanel TRUE (read case-blind). A region with no gene symbol
   (intergenic) is skipped.
2. A panel with no covered gene is left out, so its samples are reported as
   panel_without_coverage rather than read as "nothing tested".
3. QA: a genomic event whose panel has no coverage is one
   panel_without_coverage issue. An alteration in a gene its panel does not
   cover is an alteration_off_panel issue ("<panel>: <gene>"); it should not
   happen, and points at coverage and calls from different releases.
4. Fusions are not checked: a fusion is detected through the gene on the
   panel, and its partner usually is not on it.

Reading the source, not a clinical rule: no version constant.
"""

from kaplora.genie import columns as c
from kaplora.genie import values as v
from kaplora.genie.records import Issue, Row
from kaplora.timeline import Event


def panel_genes(rows: list[Row]) -> dict[str, frozenset[str]]:
    """Covered genes per panel id; panels with none are left out."""
    p = c.PANEL_COVERAGE
    genes: dict[str, set[str]] = {}
    for row in rows:
        gene = row[p["gene"]].strip()
        if gene and row[p["included"]].strip().upper() == v.INCLUDED_IN_PANEL:
            genes.setdefault(row[p["panel_id"]].strip(), set()).add(gene)
    return {panel: frozenset(found) for panel, found in genes.items()}


def off_panel_issues(events: list[Event], genes_by_panel: dict[str, frozenset[str]]) -> list[Issue]:
    """QA issues for genomic events whose panel or alterations do not match coverage."""
    issues = []
    for e in events:
        if e.event_type != "genomic":
            continue
        panel = e.attributes["panel"]
        if panel not in genes_by_panel:
            issues.append(Issue("panel_without_coverage", panel))
            continue
        for a in e.attributes["alterations"]:
            if a["kind"] != "fusion" and a["gene"] not in genes_by_panel[panel]:
                issues.append(Issue("alteration_off_panel", f"{panel}: {a['gene']}"))
    return issues
