"""Tests for kaplora.genie.genomic: panel-test rows plus genomic calls ->
one genomic event per sequenced sample (docs/events.md, genomic).
"""

from kaplora.genie import columns as c
from kaplora.genie import values as v
from kaplora.genie.genomic import build_genomic_events
from kaplora.genie.records import Row, SampleCalls

P, M, F = c.PANEL_TEST, c.MUTATION, c.FUSION


def panel_test(
    sample_id: str = "GENIE-SYN-0001-1",
    report_day: str = "400",
    specimen_day: str = "380",
    sample_type: str = v.SAMPLE_METASTATIC,
    assay: str = "SYN-PANEL",
) -> Row:
    return {
        P["record_id"]: "SYN-0001", P["cancer_seq"]: "0", P["report_day"]: report_day,
        P["specimen_day"]: specimen_day, P["sample_id"]: sample_id,
        P["sample_type"]: sample_type, P["assay"]: assay,
    }


def mutation(gene: str, variant_class: str, protein_change: str, sample_id: str = "GENIE-SYN-0001-1") -> Row:
    return {M["sample_id"]: sample_id, M["gene"]: gene, M["variant_class"]: variant_class, M["protein_change"]: protein_change}


def fusion(gene: str, text: str, sample_id: str = "GENIE-SYN-0001-1") -> Row:
    return {F["sample_id"]: sample_id, F["gene"]: gene, F["fusion"]: text}


def build(rows: list[Row], calls: dict[str, SampleCalls] | None = None):
    return build_genomic_events(rows, calls or {})


def test_event_is_on_the_report_day_with_the_specimen_day_kept():
    # The result could not be acted on before the report came back.
    events, issues = build([panel_test()], {"GENIE-SYN-0001-1": SampleCalls()})
    assert issues == []
    [event] = events
    assert (event.event_type, event.day) == ("genomic", 400)
    assert event.attributes == {
        "sample_id": "GENIE-SYN-0001-1", "specimen": "metastatic", "sample_type": v.SAMPLE_METASTATIC,
        "panel": "SYN-PANEL", "specimen_day": 380, "alterations": [],
    }


def test_blank_specimen_day_is_left_out():
    [event], _ = build([panel_test(specimen_day="")])
    assert "specimen_day" not in event.attributes


def test_sample_with_no_calls_is_sequenced_with_nothing_found():
    # The panel was read and nothing was found: an empty list, not a missing event.
    [event], issues = build([panel_test()])
    assert event.attributes["alterations"] == [] and issues == []


def test_mutations_keep_raw_text_and_silent_ones_are_dropped():
    calls = SampleCalls(mutations=[
        mutation("ESR1", v.VARIANT_MISSENSE, "p.D538G"),
        mutation("TP53", v.VARIANT_SILENT, "p.P72P"),  # protein unchanged
        mutation("PTEN", v.VARIANT_NONSENSE, "p.R130*"),
    ])
    [event], _ = build([panel_test()], {"GENIE-SYN-0001-1": calls})
    assert event.attributes["alterations"] == [
        {"gene": "ESR1", "kind": "mutation", "variant_class": v.VARIANT_MISSENSE, "protein_change": "p.D538G"},
        {"gene": "PTEN", "kind": "mutation", "variant_class": v.VARIANT_NONSENSE, "protein_change": "p.R130*"},
    ]


def test_undocumented_variant_class_is_dropped_and_counted():
    calls = SampleCalls(mutations=[mutation("PIK3CA", "Missense", "p.H1047R")])
    [event], issues = build([panel_test()], {"GENIE-SYN-0001-1": calls})
    assert event.attributes["alterations"] == []
    assert [(i.kind, i.detail) for i in issues] == [("undocumented_value", "Variant_Classification: Missense")]


def test_copy_number_kept_only_at_plus_or_minus_two():
    calls = SampleCalls(copy_number=[
        ("ERBB2", "2"), ("CCND1", "1"), ("RB1", "-2"), ("NF1", "-1.5"), ("MYC", "0"),
        ("FGFR1", "NA"),  # not assessed in this sample: nothing, and no issue
        ("GATA3", ""),
    ])
    [event], issues = build([panel_test()], {"GENIE-SYN-0001-1": calls})
    assert event.attributes["alterations"] == [
        {"gene": "ERBB2", "kind": "amplification"},
        {"gene": "RB1", "kind": "deletion"},
    ]
    assert issues == []


def test_non_numeric_copy_number_is_counted_and_skipped():
    calls = SampleCalls(copy_number=[("ERBB2", "amp")])
    [event], issues = build([panel_test()], {"GENIE-SYN-0001-1": calls})
    assert event.attributes["alterations"] == []
    assert [i.kind for i in issues] == ["copy_number_not_numeric"]


def test_fusions_keep_raw_text_once_per_gene():
    # A two-gene fusion is listed under each partner; exact repeats are dropped.
    calls = SampleCalls(fusions=[
        fusion("ESR1", "ESR1-CCDC170 fusion"),
        fusion("CCDC170", "ESR1-CCDC170 fusion"),
        fusion("ESR1", "ESR1-CCDC170 fusion"),
    ])
    [event], _ = build([panel_test()], {"GENIE-SYN-0001-1": calls})
    assert event.attributes["alterations"] == [
        {"gene": "ESR1", "kind": "fusion", "fusion": "ESR1-CCDC170 fusion"},
        {"gene": "CCDC170", "kind": "fusion", "fusion": "ESR1-CCDC170 fusion"},
    ]


def test_alterations_are_ordered_mutations_then_copy_number_then_fusions():
    calls = SampleCalls(
        fusions=[fusion("FGFR2", "FGFR2-TACC2 fusion")],
        copy_number=[("ERBB2", "2")],
        mutations=[mutation("PIK3CA", v.VARIANT_MISSENSE, "p.H1047R")],
    )
    [event], _ = build([panel_test()], {"GENIE-SYN-0001-1": calls})
    assert [a["kind"] for a in event.attributes["alterations"]] == ["mutation", "amplification", "fusion"]


def test_missing_report_day_is_counted_and_emits_nothing():
    # Without a report day we cannot say when the result was known.
    events, issues = build([panel_test(report_day="")])
    assert events == []
    assert [i.kind for i in issues] == ["genomic_sample_without_report_day"]


def test_primary_sample_maps_to_primary():
    [event], _ = build([panel_test(sample_type=v.SAMPLE_PRIMARY)])
    assert event.attributes["specimen"] == "primary"


def test_local_recurrence_maps_to_unknown_and_keeps_raw_wording():
    # Neither the untreated primary nor a distant metastasis.
    [event], issues = build([panel_test(sample_type=v.SAMPLE_LOCAL_RECURRENCE)])
    assert event.attributes["specimen"] == "unknown"
    assert event.attributes["sample_type"] == v.SAMPLE_LOCAL_RECURRENCE
    assert issues == []


def test_undocumented_sample_type_is_unknown_and_counted():
    [event], issues = build([panel_test(sample_type="Metastasis")])
    assert event.attributes["specimen"] == "unknown"
    assert [(i.kind, i.detail) for i in issues] == [("undocumented_value", "sample_type: Metastasis")]


def test_one_event_per_sample():
    # Each sample is its own snapshot: the primary at diagnosis, a metastasis later.
    rows = [
        panel_test("GENIE-SYN-0001-1", report_day="30", sample_type=v.SAMPLE_PRIMARY),
        panel_test("GENIE-SYN-0001-2", report_day="900"),
    ]
    calls = {"GENIE-SYN-0001-2": SampleCalls(mutations=[mutation("ESR1", v.VARIANT_MISSENSE, "p.Y537S", "GENIE-SYN-0001-2")])}
    events, _ = build(rows, calls)
    assert [(e.day, e.attributes["sample_id"], len(e.attributes["alterations"])) for e in events] == [
        (30, "GENIE-SYN-0001-1", 0), (900, "GENIE-SYN-0001-2", 1),
    ]
