"""One patient's GENIE rows -> timeline events. Pure: no I/O.

Attribute keys follow docs/events.md. Days are from index diagnosis.

1. diagnosis at day 0 with the raw stage, and histology if recorded.
2. Three biomarker events at day 0 (ER, PR, HER2), specimen primary, raw
   source wording. HER2 is one event carrying IHC, ISH and the summary.
3. One metastasis event per site flagged present, on that site's day, with
   our site word and status new. A flagged site with no day is an issue.
4. Per drug in each regimen: treatment_start, and treatment_end if an end
   day is recorded. `regimen` is the regimen number as text. A named drug
   with no start day is an issue and emits nothing.
5. A redacted trial drug gets a start and never an end: GENIE sets its end
   equal to its start to hide the duration, so the end is unknown.
6. A regimen starting on or after the death day is an issue; its events are
   still emitted.
7. One assessment per imaging report and per oncologist note. `progressing`
   is true only for "Progressing/Worsening/Enlarging"; "Mixed" is not.
8. death, if a death day is recorded.
9. One lab event per tumor-marker result, with the raw marker name, the
   numeric value and the raw unit. A result with no day or a non-numeric
   value is an issue and emits nothing.
10. One genomic event per panel-test row with a report day, carrying that
    sample's alterations (genie/genomic.py; which calls are kept is rule
    alt-v1).
"""

from kaplora.genie import columns as c
from kaplora.genie import drugs
from kaplora.genie.genomic import build_genomic_events
from kaplora.genie import values as v
from kaplora.genie.records import Issue, PatientRows, Row, day_cell
from kaplora.timeline import Event

_RECEPTOR_MARKERS = (("ER", "er"), ("PR", "pr"))


def _diagnosis_events(dx: Row) -> list[Event]:
    d = c.DIAGNOSIS
    attributes = {"stage": dx[d["stage"]]}
    if dx[d["histology"]]:
        attributes["histology"] = dx[d["histology"]]
    events = [Event("diagnosis", 0, attributes)]
    for marker, key in _RECEPTOR_MARKERS:
        events.append(Event("biomarker", 0, {"marker": marker, "specimen": "primary", "value": dx[d[key]]}))
    her2 = {
        "marker": "HER2", "specimen": "primary",
        "ihc": dx[d["her2_ihc"]], "ish": dx[d["her2_ish"]], "value": dx[d["her2_summary"]],
    }
    events.append(Event("biomarker", 0, her2))
    return events


def _metastasis_events(dx: Row) -> tuple[list[Event], list[Issue]]:
    events, issues = [], []
    for site in c.MET_SITES:
        if dx[c.DIAGNOSIS_PER_SITE["site_flag"].format(site=site)].strip() != v.MET_PRESENT:
            continue
        day = day_cell(dx, c.DIAGNOSIS_PER_SITE["site_day"].format(site=site))
        if day is None:
            issues.append(Issue("metastasis_without_day", site))
            continue
        events.append(Event("metastasis", day, {"site": v.SITE_FROM_SOURCE.get(site, site), "status": "new"}))
    return events, issues


def _treatment_events(
    regimens: list[Row], death_day: int | None, drug_index: dict[str, str]
) -> tuple[list[Event], list[Issue]]:
    events, issues = [], []
    for row in regimens:
        regimen = row[c.REGIMEN["regimen_number"]].strip()
        starts = []
        for slot in c.DRUG_SLOTS:
            name = row[c.REGIMEN_PER_DRUG["drug_name"].format(slot=slot)].strip()
            if not name:
                continue
            drug_id = drugs.resolve(name, drug_index)
            if drug_id.startswith(drugs.UNRESOLVED_PREFIX):
                issues.append(Issue("unresolved_drug", drug_id))
            start = day_cell(row, c.REGIMEN_PER_DRUG["drug_start_day"].format(slot=slot))
            if start is None:
                issues.append(Issue("drug_without_start", f"regimen {regimen}"))
                continue
            starts.append(start)
            attributes = {"drug_id": drug_id, "regimen": regimen}
            events.append(Event("treatment_start", start, dict(attributes)))
            end = day_cell(row, c.REGIMEN_PER_DRUG["drug_end_or_last_given_day"].format(slot=slot))
            if end is not None and drug_id != drugs.REDACTED_DRUG_ID:
                events.append(Event("treatment_end", end, dict(attributes)))
        if starts and death_day is not None and min(starts) >= death_day:
            issues.append(Issue("regimen_after_death", f"regimen {regimen}"))
    return events, issues


def _assessment_events(rows: list[Row], cols: dict[str, str], day_key: str, source: str) -> list[Event]:
    events = []
    for row in rows:
        day = day_cell(row, cols[day_key])
        if day is None:
            raise ValueError(f"{cols[day_key]}: assessment has no day")
        status = row[cols["status"]]
        attributes = {"source": source, "status": status, "progressing": status.strip() == v.STATUS_PROGRESSING}
        events.append(Event("assessment", day, attributes))
    return events


def _lab_events(rows: list[Row]) -> tuple[list[Event], list[Issue]]:
    t = c.TUMOR_MARKER
    events, issues = [], []
    for row in rows:
        marker = row[t["marker"]].strip()
        day = day_cell(row, t["collection_day"])
        try:
            value = float(row[t["value"]])
        except ValueError:
            issues.append(Issue("tumor_marker_not_numeric", marker))
            continue
        if day is None:
            issues.append(Issue("tumor_marker_without_day", marker))
            continue
        events.append(Event("lab", day, {"marker": marker, "value": value, "unit": row[t["unit"]].strip()}))
    return events, issues


def build_events(
    rows: PatientRows, dx_day_from_birth: int, drug_index: dict[str, str]
) -> tuple[list[Event], list[Issue]]:
    """Events and QA issues for one patient with exactly one index diagnosis."""
    dx = rows.diagnoses[0]
    death_from_birth = day_cell(rows.patient, c.PATIENT["death_day_from_birth"])
    death_day = None if death_from_birth is None else death_from_birth - dx_day_from_birth

    events = _diagnosis_events(dx)
    met_events, issues = _metastasis_events(dx)
    treatment_events, treatment_issues = _treatment_events(rows.regimens, death_day, drug_index)
    events += met_events + treatment_events
    issues += treatment_issues
    events += _assessment_events(rows.scans, c.IMAGING, "scan_day", "imaging")
    events += _assessment_events(rows.visits, c.MED_ONC, "visit_day", "med_onc")
    lab_events, lab_issues = _lab_events(rows.markers)
    events += lab_events
    issues += lab_issues
    genomic_events, genomic_issues = build_genomic_events(rows.panel_tests, rows.genomic)
    events += genomic_events
    issues += genomic_issues
    if death_day is not None:
        events.append(Event("death", death_day, {}))
    return events, issues
