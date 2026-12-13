"""Panel-test rows plus genomic calls -> genomic events. Pure: no I/O.

Attribute keys follow docs/events.md (genomic). Which calls are kept is
rule alt-v1 (kaplora/rules/alterations.py); this module only reads source
rows and applies it.

1. One genomic event per panel-test row, on its report day: the day the
   result existed. A row with no report day is an issue and emits nothing.
2. specimen_day is the biopsy or surgery day, kept when recorded.
3. sample_type maps to primary / metastatic / unknown; the raw wording is
   kept as sample_type. Wording not in values.py is an undocumented_value
   issue and maps to unknown.
4. panel is always set: an empty alterations list means nothing was found
   among the genes on that panel, not that no gene was altered.
5. Alterations are listed mutations, then copy number, then fusions, each
   in file order.
6. Mutations keep raw variant_class and protein_change. A class outside the
   MAF vocabulary is an undocumented_value issue (and dropped by alt-v1).
7. Copy number: "NA" or blank means not assessed and is skipped silently;
   other non-numeric text is a copy_number_not_numeric issue.
8. Fusions keep the raw fusion text, once per gene: a two-gene fusion is
   listed under each partner, and exact repeats are dropped.
"""

from kaplora.genie import columns as c
from kaplora.genie import values as v
from kaplora.genie.records import Issue, Row, SampleCalls, day_cell
from kaplora.rules.alterations import copy_number_kind, mutation_kept
from kaplora.timeline import Event

_UNKNOWN_SPECIMEN = "unknown"


def _mutations(rows: list[Row]) -> tuple[list[dict], list[Issue]]:
    m = c.MUTATION
    kept, issues = [], []
    for row in rows:
        variant_class = row[m["variant_class"]].strip()
        if variant_class not in v.VARIANT_CLASSES:
            issues.append(Issue("undocumented_value", f"{m['variant_class']}: {variant_class}"))
        if mutation_kept(variant_class):
            kept.append({
                "gene": row[m["gene"]].strip(), "kind": "mutation",
                "variant_class": variant_class, "protein_change": row[m["protein_change"]].strip(),
            })
    return kept, issues


def _copy_number(calls: list[tuple[str, str]]) -> tuple[list[dict], list[Issue]]:
    kept, issues = [], []
    for gene, cell in calls:
        text = cell.strip()
        if text in v.CNA_NOT_ASSESSED:
            continue
        try:
            call = float(text)
        except ValueError:
            issues.append(Issue("copy_number_not_numeric", text))
            continue
        kind = copy_number_kind(call)
        if kind is not None:
            kept.append({"gene": gene.strip(), "kind": kind})
    return kept, issues


def _fusions(rows: list[Row]) -> list[dict]:
    f = c.FUSION
    kept, seen = [], set()
    for row in rows:
        gene, text = row[f["gene"]].strip(), row[f["fusion"]].strip()
        if (gene, text) not in seen:
            seen.add((gene, text))
            kept.append({"gene": gene, "kind": "fusion", "fusion": text})
    return kept


def _specimen(sample_type: str) -> tuple[str, list[Issue]]:
    if sample_type in v.SPECIMEN_FROM_SAMPLE_TYPE:
        return v.SPECIMEN_FROM_SAMPLE_TYPE[sample_type], []
    return _UNKNOWN_SPECIMEN, [Issue("undocumented_value", f"{c.PANEL_TEST['sample_type']}: {sample_type}")]


def build_genomic_events(
    panel_tests: list[Row], calls_by_sample: dict[str, SampleCalls]
) -> tuple[list[Event], list[Issue]]:
    """One genomic event per panel-test row with a report day, and QA issues."""
    p = c.PANEL_TEST
    events, issues = [], []
    for row in panel_tests:
        day = day_cell(row, p["report_day"])
        if day is None:
            issues.append(Issue("genomic_sample_without_report_day", row[p["assay"]].strip()))
            continue
        sample_id = row[p["sample_id"]].strip()
        sample_type = row[p["sample_type"]].strip()
        specimen, specimen_issues = _specimen(sample_type)
        calls = calls_by_sample.get(sample_id, SampleCalls())
        mutations, mutation_issues = _mutations(calls.mutations)
        copy_number, copy_issues = _copy_number(calls.copy_number)
        attributes = {
            "sample_id": sample_id, "specimen": specimen, "sample_type": sample_type,
            "panel": row[p["assay"]].strip(),
        }
        specimen_day = day_cell(row, p["specimen_day"])
        if specimen_day is not None:
            attributes["specimen_day"] = specimen_day
        attributes["alterations"] = mutations + copy_number + _fusions(calls.fusions)
        events.append(Event("genomic", day, attributes))
        issues += specimen_issues + mutation_issues + copy_issues
    return events, issues
