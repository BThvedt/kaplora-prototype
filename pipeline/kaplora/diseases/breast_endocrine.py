"""Breast endocrine resistance at a decision point. Pure: no I/O.

Part of the breast disease module: reach it through diseases.get("breast").
Definitions follow the ESMO ABC consensus guidelines (ABC4 wording; VERIFY
against ABC6/7, which revised the secondary definition). Any logic change
bumps ENDOCRINE_RESISTANCE_RULE_VERSION and needs a new dataset load.
Mirrored in docs/rules/endocrine-resistance.md.

Inputs: HR status, the relapse day (advanced-disease day) and the lines
before the decision point. Endocrine therapy (ET) is any drug in
ENDOCRINE_CLASSES. Output: a label, the basis that fired, and the endocrine
classes involved.

1. HR negative: not_applicable. HR unknown: unknown.
2. Metastatic evidence is read first, so the most recent evidence wins. In
   the first prior metastatic line where an ET drug was progressed on:
   progression less than 183 days after that line's ET started is primary;
   183 days or more is secondary. Classes: the ET classes progressed on.
3. Otherwise adjuvant evidence. All adjuvant ET drugs are one course, from
   the first start to the last end, gaps ignored.
   a. Any adjuvant ET drug with no recorded end, or no relapse day: unknown.
   b. Relapse on or before the last end (on treatment): primary if less than
      730 days after the first start, else secondary. Classes: the ET
      classes being taken on the relapse day.
   c. Relapse within 365 days after the last end: secondary. Classes: the
      ET classes of the drug(s) that ended last.
   d. Later relapse: sensitive, no classes.
4. No adjuvant ET: sensitive. Basis endocrine_naive if no ET was ever given,
   no_progression_on_endocrine_therapy if metastatic ET was given.
"""

from kaplora.timeline import DrugCourse, PriorLine

ENDOCRINE_RESISTANCE_RULE_VERSION = "endo-res-v1"

# A CDK4/6 inhibitor is not endocrine therapy on its own.
ENDOCRINE_CLASSES = frozenset({
    "class:aromatase_inhibitor", "class:serm", "class:serd", "class:ovarian_suppression",
})

ADJUVANT_PRIMARY_DAYS = 730  # the first 2 years of adjuvant ET
ADJUVANT_COMPLETED_DAYS = 365  # within 12 months of completing adjuvant ET
METASTATIC_PRIMARY_DAYS = 183  # the first 6 months of metastatic ET


def _endocrine(line: PriorLine) -> list[DrugCourse]:
    return [c for c in line.courses if ENDOCRINE_CLASSES.intersection(c.class_ids)]


def _result(label: str, basis: str, courses: list[DrugCourse] = ()) -> dict:
    classes = sorted({k for c in courses for k in c.class_ids if k in ENDOCRINE_CLASSES})
    return {
        "endocrine_resistance": label,
        "endocrine_resistance_basis": basis,
        "endocrine_resistance_classes": classes,
    }


def endocrine_resistance(hr: str, relapse_day: int | None, prior_lines: list[PriorLine]) -> dict:
    if hr == "negative":
        return _result("not_applicable", "hr_negative")
    if hr != "positive":
        return _result("unknown", "hr_unknown")

    metastatic = [line for line in prior_lines if line.line_no >= 1]
    for line in sorted(metastatic, key=lambda line: line.line_no):
        courses = _endocrine(line)
        progressed = [c for c in courses if c.progressed_on_day is not None]
        if not progressed:
            continue
        days = min(c.progressed_on_day for c in progressed) - min(c.start_day for c in courses)
        if days < METASTATIC_PRIMARY_DAYS:
            return _result("primary", "progression_within_6_months_of_metastatic_et", progressed)
        return _result("secondary", "progression_after_6_months_of_metastatic_et", progressed)

    adjuvant = [c for line in prior_lines if line.line_no == 0 for c in _endocrine(line)]
    if not adjuvant:
        given = any(_endocrine(line) for line in metastatic)
        return _result("sensitive", "no_progression_on_endocrine_therapy" if given else "endocrine_naive")
    if relapse_day is None:
        return _result("unknown", "relapse_day_unknown")
    if any(c.end_day is None for c in adjuvant):
        return _result("unknown", "adjuvant_et_end_not_recorded")

    first_start = min(c.start_day for c in adjuvant)
    last_end = max(c.end_day for c in adjuvant)
    if relapse_day <= last_end:
        taking = [c for c in adjuvant if c.start_day <= relapse_day <= c.end_day]
        if relapse_day - first_start < ADJUVANT_PRIMARY_DAYS:
            return _result("primary", "relapse_in_first_2_years_of_adjuvant_et", taking)
        return _result("secondary", "relapse_on_adjuvant_et_after_2_years", taking)
    if relapse_day - last_end <= ADJUVANT_COMPLETED_DAYS:
        last = [c for c in adjuvant if c.end_day == last_end]
        return _result("secondary", "relapse_within_12_months_of_adjuvant_et", last)
    return _result("sensitive", "relapse_more_than_12_months_after_adjuvant_et")
