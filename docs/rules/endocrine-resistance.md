# Endocrine resistance rule (breast)

Version: endo-res-v1. Code: `endocrine_resistance` in
`pipeline/kaplora/diseases/breast_endocrine.py`, part of the breast disease
module and reached through `diseases.get("breast")`. Tests:
`pipeline/kaplora/tests/test_breast_endocrine.py`. Any change to the logic
bumps `ENDOCRINE_RESISTANCE_RULE_VERSION`, updates the module docstring and
this file in the same commit, and triggers a new dataset load.

## What it is for

A label for how the cancer has behaved on endocrine therapy (ET) up to a
decision day. Trials use it to define who they enrolled, so it decides which
trials apply and which cohort patients are comparable. It is derived per
decision point and stored in `decision_points.disease_features` as three
keys: `endocrine_resistance` (primary | secondary | sensitive | unknown |
not_applicable), `endocrine_resistance_basis` (which criterion fired) and
`endocrine_resistance_classes` (the endocrine classes involved).

## Rule

Inputs are plain values: HR status, the relapse day (advanced-disease day)
and the lines before the decision point, each drug with its classes, start,
end and the day it was progressed on (`decision-points.md`, rules 3-4).
Endocrine therapy is any drug in an aromatase inhibitor, SERM, SERD or
ovarian suppression class.

1. HR negative: not_applicable. HR unknown: unknown.
2. Metastatic evidence is read first, so the most recent evidence wins. In
   the first prior metastatic line where an ET drug was progressed on:
   progression less than 183 days after that line's ET started is primary;
   183 days or more is secondary. Classes: the ET classes progressed on.
3. Otherwise adjuvant evidence. All adjuvant ET drugs are one course, from
   the first start to the last end, gaps ignored.
   a. Any adjuvant ET drug with no recorded end, or no relapse day: unknown.
   b. Relapse on or before the last end (on treatment): primary if less
      than 730 days after the first start, else secondary. Classes: the ET
      classes being taken on the relapse day.
   c. Relapse within 365 days after the last end: secondary. Classes: the
      ET classes of the drug(s) that ended last.
   d. Later relapse: sensitive, no classes.
4. No adjuvant ET: sensitive. Basis `endocrine_naive` if no ET was ever
   given, `no_progression_on_endocrine_therapy` if metastatic ET was given.

## Why

- The definitions are the ESMO ABC consensus ones (ABC4 wording): primary
  is relapse in the first 2 years of adjuvant ET or progression within 6
  months of first-line ET; secondary is relapse on adjuvant ET after 2
  years, within 12 months of completing it, or progression at 6 months or
  later.
- The label pools all endocrine agents, as the guideline does: it describes
  the tumour's behaviour on ET as a whole. Which agent it happened on is
  kept separately in the classes key, because progression on tamoxifen and
  on an aromatase inhibitor are different facts for the next treatment and
  for trial eligibility ("progressed on or within 12 months of an adjuvant
  aromatase inhibitor").
- Most recent evidence wins because the guideline does not say what to do
  when adjuvant and metastatic evidence disagree; the basis shows which was
  used.
- Rule 2 uses the first metastatic ET line progressed on because the
  guideline speaks of first-line ET: a long second line does not turn
  primary resistance into secondary.
- Endocrine-naive patients are sensitive because first-line trials group
  de novo patients with late relapsers.
- A CDK4/6 inhibitor is not endocrine therapy on its own, so it never
  appears in the classes key.
- An unrecorded adjuvant end is unknown, not a guess: the patient may have
  been on treatment at relapse or have finished years before.

## Known limitations

- VERIFY with the advisor and against the current ABC6/7 text, which revised
  the secondary definition; this rule uses the ABC4 wording.
- The day cut-offs (730, 365, 183) are conversions of 2 years, 12 months
  and 6 months.
- One adjuvant course from first start to last end: a real break in the
  middle counts as time on treatment.
- "Adjuvant" is any treatment before advanced disease; neoadjuvant ET is
  not separated.
- "Progressed on" in rule 2 inherits the 30-day placeholder window from the
  decision-point rule.
- A redacted or unresolved drug has no classes, so ET given under a masked
  trial name is invisible here.
- Feeds cohort matching. The index patient's label is built from intake by
  the same function.
