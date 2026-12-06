"""Breast menopausal status at a decision point. Pure: no I/O.

Part of the breast disease module: reach it through diseases.get("breast").
A status is given only when a trustworthy criterion fires; otherwise it is
unknown. Reasoning in docs/rules/menopausal.md. Any logic change bumps
MENOPAUSAL_RULE_VERSION and needs a new dataset load.

Inputs: sex (source wording), exact age in years on the decision day, the
decision day, and the lines before it. The treatment starting at the
decision is never passed in.

1. Sex male: not_applicable. Sex anything other than female or male:
   unknown (sex_not_female_or_male).
2. Postmenopausal if either:
   a. a prior aromatase inhibitor was given with no overlapping ovarian
      suppression (any overlap, even partial, disqualifies that course);
   b. age is 60 or over.
3. Premenopausal if either:
   a. ovarian suppression is ongoing, or ended within 365 days before the
      decision day;
   b. age is under 40 and there was no prior chemotherapy. A prior drug with
      no known class might have been chemotherapy, so it blocks this.
4. Criteria from 2 and 3 both firing: unknown, basis conflict.
5. Nothing firing: unknown, basis no_criterion.
6. When two criteria on the same side fire, the treatment signal (a) is
   the basis.
"""

from kaplora.timeline import DrugCourse, PriorLine

MENOPAUSAL_RULE_VERSION = "meno-v1"

POSTMENOPAUSAL_AGE = 60  # VERIFY
PREMENOPAUSAL_AGE = 40  # VERIFY
SUPPRESSION_RECENT_DAYS = 365  # VERIFY

_AROMATASE_INHIBITOR = "class:aromatase_inhibitor"
_OVARIAN_SUPPRESSION = "class:ovarian_suppression"

# Cytotoxic classes, including the payload classes of antibody-drug
# conjugates. Used only by criterion 3b. VERIFY.
CHEMOTHERAPY_CLASSES = frozenset({
    "class:taxane", "class:anthracycline", "class:platinum", "class:alkylating_agent",
    "class:antimetabolite", "class:fluoropyrimidine", "class:microtubule_inhibitor",
    "class:microtubule_agent", "payload_class:top1_payload", "payload_class:microtubule_payload",
})


def _result(status: str, basis: str) -> dict[str, str]:
    return {"menopausal": status, "menopausal_basis": basis}


def _overlap(a: DrugCourse, b: DrugCourse, as_of_day: int) -> bool:
    """True if the two courses share any day; an unrecorded end runs to the decision day."""
    a_end = as_of_day if a.end_day is None else a.end_day
    b_end = as_of_day if b.end_day is None else b.end_day
    return a.start_day <= b_end and b.start_day <= a_end


def menopausal_status(
    sex: str | None, age_years: float | None, as_of_day: int, prior_lines: list[PriorLine]
) -> dict[str, str]:
    sex_word = (sex or "").strip().lower()
    if sex_word == "male":
        return _result("not_applicable", "male")
    if sex_word != "female":
        return _result("unknown", "sex_not_female_or_male")

    courses = [c for line in prior_lines for c in line.courses]
    suppression = [c for c in courses if _OVARIAN_SUPPRESSION in c.class_ids]
    inhibitors = [c for c in courses if _AROMATASE_INHIBITOR in c.class_ids]

    post = None
    if any(not any(_overlap(ai, s, as_of_day) for s in suppression) for ai in inhibitors):
        post = "aromatase_inhibitor_without_ovarian_suppression"
    elif age_years is not None and age_years >= POSTMENOPAUSAL_AGE:
        post = "age_60_or_over"

    pre = None
    if any(s.end_day is None or s.end_day >= as_of_day - SUPPRESSION_RECENT_DAYS for s in suppression):
        pre = "ovarian_suppression"
    elif age_years is not None and age_years < PREMENOPAUSAL_AGE:
        chemo_possible = any(
            not c.class_ids or CHEMOTHERAPY_CLASSES.intersection(c.class_ids) for c in courses)
        if not chemo_possible:
            pre = "age_under_40_no_chemotherapy"

    if post and pre:
        return _result("unknown", "conflict")
    if post:
        return _result("postmenopausal", post)
    if pre:
        return _result("premenopausal", pre)
    return _result("unknown", "no_criterion")
