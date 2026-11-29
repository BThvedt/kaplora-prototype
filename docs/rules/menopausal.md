# Menopausal status rule

Status: planned, not implemented. No version assigned yet. Code will live in
the breast disease module (`pipeline/kaplora/diseases/breast.py`, reached
through `diseases.get`) because it is disease-specific. It takes plain values
(age, sex, prior treatment events, drug class membership), gets its own
version constant, and is built tests-first. Once implemented, any change to
the logic bumps the version, updates the module docstring and this file in
the same commit, and triggers a new dataset load.

## What it is for

GENIE has no reliable raw menopausal status, and the status changes over
time, so it is derived per decision point for cohort patients. A patient is
labelled only when a criterion judged at least 90% reliable fires; otherwise
the status is unknown.

GENIE has no ground truth to measure that 90% against, so the threshold is
expressed as fixed criteria, not a computed probability. The cut-offs below
marked VERIFY must be checked against the literature and the advisor before
implementation.

## Rule

Output per decision point: `status` (premenopausal | postmenopausal | unknown
| not_applicable) and `basis` (which criterion fired).

1. Only events before the decision day are read. The treatment being
   evaluated never counts.
2. Male patients: not_applicable.
3. Postmenopausal if any of:
   - age on the decision day is 60 or over (VERIFY);
   - a prior aromatase inhibitor given with no overlapping ovarian
     suppression;
   - bilateral oophorectomy, if the source records it.
4. Premenopausal if any of:
   - ovarian suppression (goserelin, leuprolide) ongoing, or ended within
     12 months before the decision day (VERIFY);
   - age under 40 on the decision day (VERIFY) and no prior chemotherapy.
5. If criteria from 3 and 4 both fire: unknown, counted in QA as a conflict.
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

## Known limitations

- A large share of the cohort will be unknown: most GENIE BPC patients were
  18-56 at sequencing. QA reports the count per status and per basis.
- The 90% figure is a judgment about each criterion, not a measured accuracy.
- Oophorectomy is probably not recorded in GENIE BPC; the criterion is kept
  for sources that do record it.
- Needs goserelin, leuprolide, the aromatase inhibitors and the chemotherapy
  classes in the ontology seed, with an ovarian-suppression class.
- "Premenopausal" on the ovarian-suppression basis means premenopausal and
  suppressed; the basis field keeps that distinction.
