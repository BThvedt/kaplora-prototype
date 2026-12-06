"""One patient's GENIE rows -> a loadable patient, or a skip. Pure: no I/O.

1. No index diagnosis row is malformed input and raises.
2. More than one index diagnosis row, or an index-cancer count above one,
   skips the patient (multiple_index_cancers): we do not choose between
   cancers. The rows win over the count cell.
3. A blank diagnosis day skips the patient (missing_diagnosis_day): death
   and last-alive are given from birth and cannot be placed without it.
4. Death and censor (last known alive) days are re-anchored from birth to
   diagnosis. Every other interval is already from diagnosis.
5. Subtype and advanced_disease_day come from the disease module. The first
   distant metastasis day is GENIE's own (stage I-III) or, failing that, the
   earliest per-site day. de_novo_metastatic means that day is 0.
6. A receptor cell whose text is not in the documented vocabulary is
   reported as an issue, by source column and exact text.
7. Raw source values are copied as they are; nothing is cleaned in place.
8. sequencing_day is the earliest panel-test report day: the day a result
   existed and the patient could enter the cohort. None with no report.
"""

from dataclasses import dataclass

from kaplora import diseases
from kaplora.genie import columns as c
from kaplora.genie import values as v
from kaplora.genie.events import build_events
from kaplora.genie.records import Issue, PatientRows, Row, day_cell
from kaplora.timeline import Event

__all__ = ["Issue", "Loaded", "PatientRows", "Skipped", "transform_patient"]

_RECEPTOR_FIELDS = ("er", "pr", "her2_ihc", "her2_ish", "her2_summary")


@dataclass(frozen=True)
class Skipped:
    record_id: str
    reason: str  # multiple_index_cancers | missing_diagnosis_day


@dataclass(frozen=True)
class Loaded:
    record_id: str
    disease: str
    institution: str | None
    birth_year: int | None
    sex: str | None
    age_dx: float | None  # raw, in years
    age_dx_days: int  # exact: days from birth to diagnosis
    stage_dx: str | None  # raw
    histology: str | None  # raw
    subtype: dict[str, str]  # derived by the disease module
    de_novo_metastatic: bool
    advanced_disease_day: int | None
    death_day: int | None
    censor_day: int | None
    sequencing_day: int | None
    events: list[Event]
    issues: list[Issue]


def _text(row: Row, column: str) -> str | None:
    return row[column].strip() or None


def _dmets_at_dx(dx: Row) -> bool | None:
    """Distant metastases at diagnosis: GENIE fills this for stage IV only."""
    answer = dx[c.DIAGNOSIS["distant_mets_at_dx"]].strip()
    if answer == v.DMETS_AT_DX_YES:
        return True
    if answer == v.DMETS_AT_DX_NO:
        return False
    return None


def _first_dmets_day(dx: Row) -> int | None:
    first = day_cell(dx, c.DIAGNOSIS["first_distant_met_day"])
    if first is not None:
        return first
    site_days = [day_cell(dx, c.DIAGNOSIS_PER_SITE["site_day"].format(site=s)) for s in c.MET_SITES]
    return min((d for d in site_days if d is not None), default=None)


def _undocumented_values(dx: Row) -> list[Issue]:
    issues = []
    for field in _RECEPTOR_FIELDS:
        column = c.DIAGNOSIS[field]
        text = dx[column].strip()
        if text and text not in v.DOCUMENTED_VALUES[field]:
            issues.append(Issue("undocumented_value", f"{column}: {text}"))
    return issues


def transform_patient(
    rows: PatientRows, drug_index: dict[str, str], disease: str = "breast"
) -> Loaded | Skipped:
    record_id = rows.patient[c.PATIENT["record_id"]]
    if not rows.diagnoses:
        raise ValueError("patient has no index diagnosis row")
    count = day_cell(rows.patient, c.PATIENT["index_cancer_count"]) or 1
    if len(rows.diagnoses) > 1 or count > 1:
        return Skipped(record_id, "multiple_index_cancers")
    dx = rows.diagnoses[0]
    dx_day = day_cell(dx, c.DIAGNOSIS["diagnosis_day_from_birth"])
    if dx_day is None:
        return Skipped(record_id, "missing_diagnosis_day")

    def from_diagnosis(column: str) -> int | None:
        day = day_cell(rows.patient, column)
        return None if day is None else day - dx_day

    module = diseases.get(disease)
    d = c.DIAGNOSIS
    stage = _text(dx, d["stage"])
    subtype = module.derive_subtype(*(_text(dx, d[field]) for field in _RECEPTOR_FIELDS))
    advanced_day = module.advanced_disease_day(stage, _dmets_at_dx(dx), _first_dmets_day(dx))
    events, event_issues = build_events(rows, dx_day, drug_index)
    age = _text(dx, d["age_dx"])
    report_days = [
        day for row in rows.panel_tests
        if (day := day_cell(row, c.PANEL_TEST["report_day"])) is not None
    ]
    return Loaded(
        record_id=record_id,
        disease=disease,
        institution=_text(rows.patient, c.PATIENT["institution"]),
        birth_year=day_cell(rows.patient, c.PATIENT["birth_year"]),
        sex=_text(rows.patient, c.PATIENT["sex"]),
        age_dx=None if age is None else float(age),
        age_dx_days=dx_day,
        stage_dx=stage,
        histology=_text(dx, d["histology"]),
        subtype=subtype,
        de_novo_metastatic=advanced_day == 0,
        advanced_disease_day=advanced_day,
        death_day=from_diagnosis(c.PATIENT["death_day_from_birth"]),
        censor_day=from_diagnosis(c.PATIENT["last_alive_day_from_birth"]),
        sequencing_day=min(report_days, default=None),
        events=events,
        issues=_undocumented_values(dx) + event_issues,
    )
