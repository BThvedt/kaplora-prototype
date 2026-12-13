"""Decision points: one per metastatic line start. Pure: no I/O.

A decision point holds what was known about the patient on the day a
metastatic line started, the treatment chosen, and how that line turned out.
Any logic change bumps DECISION_POINT_RULE_VERSION and needs a new load.
Mirrored in docs/rules/decision-points.md.

1. One point per line with line_no >= 1; as_of_day is the line's start day.
   The adjuvant line (line 0) gets none.
2. Prior lines are all lines before this one, the adjuvant line included.
   prior_drug_ids are their drugs in order of first appearance;
   prior_class_ids the classes of those drugs (drug and payload classes).
3. Progressed on is per drug. A drug was progressed on in a prior line if,
   on a progression day of that line, the patient had started it and had
   not stopped it more than PROGRESSED_ON_WINDOW_DAYS earlier. A drug with
   no recorded end counts as still being taken.
4. A metastatic line's progression days are the progressing assessments
   after its start and on or before the next line's start. The adjuvant
   line's one progression day is the advanced-disease day (the relapse).
5. exposures_by_class: per class, the settings it was given in, the last
   line it was given in, and whether any drug of that class was progressed
   on. progressed_on_classes lists the classes where that is true.
6. Known as of the day: metastasis sites and biomarker results with a day
   on or before as_of_day; per marker the latest result wins. Nothing later
   is read.
7. visceral is true if any known site is in the disease's visceral sites,
   false if sites are known and none is, unknown (None) with no known site.
8. prior_line_pfs_days is the imaging-or-oncologist rwPFS of the previous
   metastatic line; None at line 1. The outcome is that same definition for
   the line starting here.
9. The disease module is handed a DecisionContext: the decision day, sex,
   exact age at diagnosis, subtype, advanced-disease day and the prior
   lines as plain values (each drug's classes, start, end and the day it
   was progressed on). Its decision_features hook fills disease_features;
   its decision_subtype hook adds keys to subtype that hold as of the day
   (breast: menopausal status). No hook: nothing added.
10. tm_slope_90d is the tumor-marker trend as of the day, from
    rules/marker_slope.py over the disease's markers; tm_slope_reason says
    why when there is none. No markers given: no slope, reason no_results.
11. genomic_known: every genomic event (one per sequenced sample) with a
    day, the report day, on or before as_of_day, in day order, as
    {sample_id, report_day, specimen, panel, alterations} plus
    specimen_day when recorded. Empty list: nothing reported by then. Not
    merged per gene: which sample wins is a later rule's call.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from kaplora.lines_build import BuiltLine
from kaplora.rules.marker_slope import marker_slope_or_reason
from kaplora.timeline import DecisionContext, DrugCourse, Event, PriorLine

Hook = Callable[[DecisionContext], dict]

DECISION_POINT_RULE_VERSION = "dp-v1"
PROGRESSED_ON_WINDOW_DAYS = 30  # placeholder; VERIFY with the advisor
_OUTCOME = "pfs_i_or_m"


@dataclass(frozen=True)
class DecisionPoint:
    line_no: int
    as_of_day: int
    days_since_advanced: int | None
    prior_drug_ids: list[str]
    prior_class_ids: list[str]
    progressed_on_classes: list[str]
    exposures_by_class: dict[str, dict]
    prior_line_pfs_days: int | None
    subtype: dict[str, str]
    biomarkers_known: dict[str, dict]
    met_sites: list[str]
    visceral: bool | None
    treated_with_drug_ids: list[str]
    outcome_days: int | None
    outcome_event: bool | None
    disease_features: dict = field(default_factory=dict)
    tm_slope_90d: float | None = None
    tm_slope_reason: str | None = None  # why there is no slope; for QA, not stored
    genomic_known: list[dict] = field(default_factory=list)  # rule 11


def _intervals(events: list[Event], regimen_ids: list[str]) -> list[tuple[str, int, int | None]]:
    """(drug_id, start_day, end_day or None) for each drug of these regimens."""
    ends: dict[tuple[str, str], int] = {}
    for e in events:
        if e.event_type == "treatment_end":
            key = (e.attributes["regimen"], e.attributes["drug_id"])
            ends[key] = max(ends.get(key, e.day), e.day)
    return [
        (e.attributes["drug_id"], e.day, ends.get((e.attributes["regimen"], e.attributes["drug_id"])))
        for e in events
        if e.event_type == "treatment_start" and e.attributes["regimen"] in regimen_ids
    ]


def _prior_line(
    events: list[Event], built: list[BuiltLine], position: int,
    advanced_disease_day: int | None, classes_by_drug: dict[str, list[str]],
) -> PriorLine:
    """The line at `position` as prior therapy, with the day each drug was
    progressed on (rules 3 and 4)."""
    line = built[position].line
    if line.line_no == 0:
        days = [] if advanced_disease_day is None else [advanced_disease_day]
    else:
        next_start = built[position + 1].line.start_day
        days = [
            e.day for e in events
            if e.event_type == "assessment" and e.attributes.get("progressing") is True
            and line.start_day < e.day <= next_start
        ]
    courses = []
    for drug_id, start, end in _intervals(events, line.regimen_ids):
        on = [d for d in days if start <= d and (end is None or end >= d - PROGRESSED_ON_WINDOW_DAYS)]
        classes = tuple(classes_by_drug.get(drug_id, []))
        courses.append(DrugCourse(drug_id, classes, start, end, min(on, default=None)))
    return PriorLine(line.line_no, line.setting, line.start_day, tuple(courses))


def _known(events: list[Event], as_of_day: int) -> tuple[dict[str, dict], list[str]]:
    """Latest biomarker result per marker, and metastasis sites, as of the day."""
    biomarkers: dict[str, dict] = {}
    known = [e for e in events if e.day <= as_of_day]
    for e in sorted((e for e in known if e.event_type == "biomarker"), key=lambda e: e.day):
        result = {k: v for k, v in e.attributes.items() if k != "marker"}
        biomarkers[e.attributes["marker"]] = {**result, "sample_day": e.day}
    sites = sorted({e.attributes["site"] for e in known if e.event_type == "metastasis"})
    return biomarkers, sites


_GENOMIC_KEYS = ("sample_id", "report_day", "specimen_day", "specimen", "panel", "alterations")


def _genomic_known(events: list[Event], as_of_day: int) -> list[dict]:
    """Every sample reported on or before the day, in report-day order (rule 11)."""
    reported = sorted((e for e in events if e.event_type == "genomic" and e.day <= as_of_day),
                      key=lambda e: e.day)
    samples = []
    for e in reported:
        fields = {**e.attributes, "report_day": e.day}
        samples.append({k: fields[k] for k in _GENOMIC_KEYS if k in fields})
    return samples


def build_decision_points(
    events: list[Event],
    built_lines: list[BuiltLine],
    advanced_disease_day: int | None,
    subtype: dict[str, str],
    classes_by_drug: dict[str, list[str]],
    visceral_sites: frozenset[str],
    disease_features: Hook | None = None,
    tumor_markers: tuple[str, ...] = (),
    decision_subtype: Hook | None = None,
    sex: str | None = None,
    age_dx_days: int | None = None,
) -> list[DecisionPoint]:
    points = []
    prior_lines: list[PriorLine] = []
    prior_drugs: list[str] = []
    exposures: dict[str, dict] = {}
    for position, built in enumerate(built_lines):
        line = built.line
        if line.line_no >= 1:
            biomarkers, sites = _known(events, line.start_day)
            previous = built_lines[position - 1] if line.line_no >= 2 else None
            outcome = built.outcomes[_OUTCOME]
            slope, slope_reason = marker_slope_or_reason(events, line.start_day, tumor_markers)
            ctx = DecisionContext(
                line.start_day, dict(subtype), advanced_disease_day, tuple(prior_lines), sex, age_dx_days)
            points.append(DecisionPoint(
                line_no=line.line_no,
                as_of_day=line.start_day,
                days_since_advanced=(
                    None if advanced_disease_day is None else line.start_day - advanced_disease_day),
                prior_drug_ids=list(prior_drugs),
                prior_class_ids=sorted(exposures),
                progressed_on_classes=sorted(c for c, x in exposures.items() if x["progressed_on"]),
                exposures_by_class={c: {**exposures[c], "settings": sorted(exposures[c]["settings"])}
                                    for c in sorted(exposures)},
                prior_line_pfs_days=None if previous is None else previous.outcomes[_OUTCOME].days,
                subtype={**subtype, **(decision_subtype(ctx) if decision_subtype else {})},
                biomarkers_known=biomarkers,
                met_sites=sites,
                visceral=any(s in visceral_sites for s in sites) if sites else None,
                treated_with_drug_ids=list(line.drug_ids),
                outcome_days=outcome.days,
                outcome_event=outcome.event,
                disease_features=disease_features(ctx) if disease_features else {},
                tm_slope_90d=slope,
                tm_slope_reason=slope_reason,
                genomic_known=_genomic_known(events, line.start_day),
            ))
        if position + 1 == len(built_lines):
            break  # the last line is never a prior line
        # This line becomes prior therapy for every later decision point.
        prior = _prior_line(events, built_lines, position, advanced_disease_day, classes_by_drug)
        prior_lines.append(prior)
        for course in prior.courses:
            if course.drug_id not in prior_drugs:
                prior_drugs.append(course.drug_id)
            for class_id in course.class_ids:
                entry = exposures.setdefault(
                    class_id, {"settings": set(), "last_line_no": line.line_no, "progressed_on": False})
                entry["settings"].add(line.setting)
                entry["last_line_no"] = line.line_no
                entry["progressed_on"] = entry["progressed_on"] or course.progressed_on_day is not None
    return points
