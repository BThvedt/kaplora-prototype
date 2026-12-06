# Menopausal status rule

Version: meno-v1. Code: `menopausal_status` in
`pipeline/kaplora/diseases/breast_menopausal.py`, part of the breast disease
module (reached through `diseases.get("breast")`). Tests:
`pipeline/kaplora/tests/test_breast_menopausal.py`. It takes plain values
(sex, exact age in years on the decision day, the decision day, prior
lines). Any change to the logic bumps `MENOPAUSAL_RULE_VERSION`, updates the
module docstring and this file in the same commit, and triggers a new
dataset load.

## What it is for

GENIE has no reliable raw menopausal status, and the status changes over
time, so it is derived per decision point for cohort patients. A patient is
labelled only when a criterion judged at least 90% reliable fires; otherwise
the status is unknown.

GENIE has no ground truth to measure that 90% against, so the threshold is
expressed as fixed criteria, not a computed probability. The cut-offs below
marked VERIFY are named placeholder constants in the code and must still be
checked against the literature and the advisor.

## Rule

Output per decision point: `status` (premenopausal | postmenopausal | unknown
| not_applicable) and `basis` (which criterion fired).

1. Only events before the decision day are read. The treatment being
   evaluated never counts.
2. Male patients: not_applicable. Any sex value other than female or male:
   unknown, basis `sex_not_female_or_male`.
3. Postmenopausal if any of:
   - age on the decision day is 60 or over (VERIFY);
   - a prior aromatase inhibitor given with no overlapping ovarian
     suppression (any overlap, even partial, disqualifies that course);
   - bilateral oophorectomy, if the source records it (no input yet: GENIE
     has no surgery file, so the code has no such criterion).
4. Premenopausal if any of:
   - ovarian suppression (goserelin, leuprolide) ongoing, or ended within
     12 months before the decision day (VERIFY);
   - age under 40 on the decision day (VERIFY) and no prior chemotherapy.
     Chemotherapy is the cytotoxic classes plus ADC payload classes
     (`CHEMOTHERAPY_CLASSES`, VERIFY). A prior drug with no known class
     (unresolved or redacted) might have been chemotherapy and blocks this.
5. If criteria from 3 and 4 both fire: unknown, basis `conflict`, counted in
   QA.
   When two criteria on the same side fire, the treatment signal is the
   basis.
6. Everything else: unknown. This includes all patients aged 40-59 with no
   treatment signal, and patients under 40 who had chemotherapy.
7. The derived value feeds cohort matching only. The applicability audit for
   the index patient uses the status entered at intake, never this rule.

## Why

- As of the decision point, not diagnosis: a patient premenopausal at
  diagnosis may be postmenopausal or on ovarian suppression when the
  metastatic decision comes years later, and trials ask about status at
  enrollment.
- Stored in `decision_points.subtype`, with its basis, alongside the receptor
  keys: it is a patient attribute collected with receptors, and that column
  is per decision point, so the value is still as of the decision day. It is
  not in `patients.subtype`, which holds receptor keys only.
- Because the matcher hard-filters on subtype, menopausal status is a hard
  filter too; unknown matches with a flag (`services.md`).
- Rule 1 prevents leakage: using the treatment under evaluation to infer the
  covariate would let the outcome's own line inform the match.
- An aromatase inhibitor without ovarian suppression is the strongest signal,
  because it reflects the treating oncologist's judgment with the labs in
  hand.
- Age 40-59 stays unknown because natural menopause averages about 51 with a
  spread of several years, so age alone is near a coin flip in that band.
- Under 40 with prior chemotherapy stays unknown because chemotherapy can
  cause ovarian failure.
- Unknown over a forced guess: an age-only yes/no would label everyone and be
  wrong for roughly one in five (an estimate, not a measurement). Fewer,
  trustworthy labels are worth more to the matcher.

- Age on the decision day is exact: GENIE's days from birth to diagnosis
  plus the decision day, over 365.25. `age_dx` in whole years would miss
  the cut-offs by rounding.

## Known limitations

- Because the treatment starting at the decision never counts, a patient
  starting an aromatase inhibitor alone (or goserelin) at her first decision
  is not labelled by it; she is labelled only by age, or at a later decision.
  Many first-line decision points are therefore unknown.
- A partial overlap of suppression with an aromatase inhibitor blocks the
  postmenopausal signal even if the inhibitor then ran alone for years.

- A large share of the cohort will be unknown: most GENIE BPC patients were
  18-56 at sequencing. QA reports the count per status and per basis.
- The 90% figure is a judgment about each criterion, not a measured accuracy.
- Oophorectomy is probably not recorded in GENIE BPC; the criterion is kept
  for sources that do record it.
- Needs goserelin, leuprolide, the aromatase inhibitors and the chemotherapy
  classes in the ontology seed, with an ovarian-suppression class.
- "Premenopausal" on the ovarian-suppression basis means premenopausal and
  suppressed; the basis field keeps that distinction.
