"""QA report for one cohort load. Pure: no I/O.

A human reads this before the dataset is pinned (docs/ingestion.md). It
holds counts and source wording only, never a record id.

1. patients_loaded, patients_skipped, skipped_by_reason.
2. by_hr, by_her2, by_stage (raw stage text; a blank stage is "missing"),
   and hr_positive_her2_low, the first disease's target population.
3. metastatic_lines_per_patient (text keys, for JSON) and metastatic_lines.
4. median_follow_up_days: median censor day (diagnosis to last known
   alive) over loaded patients that have one; None if there are none.
5. undefined_outcomes: per rwPFS definition, metastatic lines with no
   outcome. lines_after_death: lines starting on or after the death day.
6. issues: kind -> exact detail text -> count, from the patients and from
   the reader (load-level issues such as genomic samples with no panel test).
7. patients_without_sequencing_day: loaded patients with no panel-test
   report day; they cannot be placed for delayed-entry survival fits.
8. decision_points_without_tm_slope: by reason (no_results, one_result,
   span_too_short). A missing slope is not random: patients tested less
   often, usually the stable ones, are the ones without it.
9. menopausal_by_status and menopausal_by_basis: decision points per
   menopausal status and per basis, including conflicts; empty when the
   disease derives none.
10. lines_by_stop_reason: all lines per inferred stop reason; not_recorded
    covers toxicity, completion and anything else the source cannot tell
    apart.
11. Genomic (loaded patients only):
    - genomic_events, and genomic_by_specimen (primary / metastatic /
      unknown; many unknown points at sample_type wording we do not know).
    - genomic_events_without_alterations: sequenced, nothing found. If most
      events are empty, suspect the genomic files did not join to the
      panel tests (a sample-id format mismatch), not clean tumors.
    - alterations_by_kind, over all events.
    - patients_by_alteration: patients with at least one event listing
      "<gene> <kind>", counted once each, to compare with known
      frequencies (e.g. PIK3CA mutation in roughly a third of HR+ tumors).
    - panels: panels used by loaded samples that have coverage.
    Samples with no report day or no panel-test row, panels without
    coverage and alterations off their panel are under issues.
12. line_reconciliation: regimens per placement against the source's
    curated regimen order (adjuvant, line_start, merged_switch,
    merged_after_break; docs/line-rule-validation.md). Its structural and
    source-order issues go under issues.
"""

from collections import Counter
from statistics import median

from kaplora.genie.line_reconciliation import PLACEMENTS, reconcile
from kaplora.genie.records import Issue
from kaplora.genie.transform import Loaded, Skipped
from kaplora.decision_points import DecisionPoint
from kaplora.lines_build import DEFINITIONS, BuiltLine
from kaplora.rules.marker_slope import REASONS


def _counts(values: list[str]) -> dict[str, int]:
    return dict(sorted(Counter(values).items()))


def build_qa_report(
    results: list[Loaded | Skipped],
    lines_by_record: dict[str, list[BuiltLine]],
    points_by_record: dict[str, list[DecisionPoint]] | None = None,
    load_issues: list[Issue] | None = None,
    panels: int = 0,
) -> dict:
    loaded = [r for r in results if isinstance(r, Loaded)]
    skipped = [r for r in results if isinstance(r, Skipped)]
    metastatic = {
        r.record_id: [b for b in lines_by_record.get(r.record_id, []) if b.line.line_no >= 1]
        for r in loaded
    }
    all_metastatic = [b for built in metastatic.values() for b in built]
    all_lines = [b for r in loaded for b in lines_by_record.get(r.record_id, [])]
    follow_up = [r.censor_day for r in loaded if r.censor_day is not None]

    no_slope = Counter(
        p.tm_slope_reason for points in (points_by_record or {}).values() for p in points
        if p.tm_slope_90d is None
    )
    all_points = [p for points in (points_by_record or {}).values() for p in points]
    genomic = [e for r in loaded for e in r.events if e.event_type == "genomic"]
    patients_by_alteration = Counter(
        label for r in loaded for label in {
            f"{a['gene']} {a['kind']}"
            for e in r.events if e.event_type == "genomic" for a in e.attributes["alterations"]
        }
    )
    placements: Counter = Counter()
    reconcile_issues: list[Issue] = []
    for r in loaded:
        found, found_issues = reconcile(r.events, [b.line for b in lines_by_record.get(r.record_id, [])])
        placements.update(p.placement for p in found)
        reconcile_issues += found_issues
    issues: dict[str, Counter] = {}
    for issue in [i for r in loaded for i in r.issues] + (load_issues or []) + reconcile_issues:
        issues.setdefault(issue.kind, Counter())[issue.detail] += 1

    return {
        "patients_loaded": len(loaded),
        "patients_skipped": len(skipped),
        "skipped_by_reason": _counts([s.reason for s in skipped]),
        "by_hr": _counts([r.subtype["hr"] for r in loaded]),
        "by_her2": _counts([r.subtype["her2"] for r in loaded]),
        "by_stage": _counts([r.stage_dx or "missing" for r in loaded]),
        "hr_positive_her2_low": sum(
            1 for r in loaded if r.subtype["hr"] == "positive" and r.subtype["her2"] == "low"
        ),
        "metastatic_lines_per_patient": _counts([str(len(built)) for built in metastatic.values()]),
        "metastatic_lines": len(all_metastatic),
        "median_follow_up_days": median(follow_up) if follow_up else None,
        "undefined_outcomes": {
            name: sum(1 for b in all_metastatic if b.outcomes[name].days is None) for name in DEFINITIONS
        },
        "patients_without_sequencing_day": sum(1 for r in loaded if r.sequencing_day is None),
        "decision_points_without_tm_slope": {reason: no_slope[reason] for reason in REASONS},
        "menopausal_by_status": _counts(
            [p.subtype["menopausal"] for p in all_points if "menopausal" in p.subtype]),
        "menopausal_by_basis": _counts(
            [p.subtype["menopausal_basis"] for p in all_points if "menopausal_basis" in p.subtype]),
        "lines_by_stop_reason": _counts([b.stop_reason or "not_recorded" for b in all_lines]),
        "lines_after_death": sum(1 for b in all_lines if b.after_death),
        "genomic_events": len(genomic),
        "genomic_by_specimen": _counts([e.attributes["specimen"] for e in genomic]),
        "genomic_events_without_alterations": sum(1 for e in genomic if not e.attributes["alterations"]),
        "alterations_by_kind": _counts([a["kind"] for e in genomic for a in e.attributes["alterations"]]),
        "patients_by_alteration": dict(sorted(patients_by_alteration.items())),
        "panels": panels,
        "line_reconciliation": {placement: placements[placement] for placement in sorted(PLACEMENTS)},
        "issues": {kind: dict(sorted(counter.items())) for kind, counter in sorted(issues.items())},
    }
