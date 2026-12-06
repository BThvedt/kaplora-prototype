# Breast subtype rule

Version: breast-subtype-v2. Code: `derive_subtype` in
`pipeline/kaplora/diseases/breast.py` (reached through `diseases.get`).
Tests: `pipeline/kaplora/tests/test_breast_subtype.py`. Any change to the
logic bumps `SUBTYPE_RULE_VERSION`, updates the module docstring and this
file in the same commit, and triggers a new dataset load.

## Rule

Inputs are the five raw receptor fields at diagnosis: ER, PR, HER2 IHC,
HER2 ISH, HER2 summary. Output is `{"hr": ..., "her2": ...}`, stored in
`patients.subtype`. The raw fields are kept as `biomarker` events.

Reading a field:

- ER, PR, ISH and summary are read as positive, negative or missing from an
  exact list of wording (case and surrounding spaces ignored).
  Positive: `Positive`, `Positive/elevated`, `Positive [amplified]`,
  `Positive/elevated/amplified`. Negative: `Negative`, `Negative/normal`,
  `Negative not amplified`, `Negative/normal within normal limits`.
  Anything else is missing.
- The IHC score is the lone digit 0-3 in the text (`Score 0`,
  `Score of 1+`, ...). No such digit: missing.

HR status:

1. Positive if ER or PR is positive.
2. Negative only if both are negative.
3. Otherwise unknown.

HER2 category, first match wins:

1. IHC 3+: positive, whatever ISH says.
2. ISH positive: positive, even with IHC 0, 1+ or missing.
3. IHC 2+: low if ISH is negative; otherwise positive if the summary is
   positive; otherwise unknown.
4. IHC 1+: low.
5. IHC 0: zero.
6. No usable IHC: positive if the summary is positive; otherwise unknown.

## Why

- HER2-low (IHC 1+, or 2+ and not amplified) is the population the
  deruxtecan trials enrolled. GENIE's own `bca_subtype` only splits HER2
  positive from negative, so the category has to be derived from the raw
  score.
- A negative ISH or summary without an IHC score cannot tell low from zero,
  so it gives unknown, not a guess.
- The wording list is exact, not a prefix match. A value such as
  "Positive, low" on the summary field would otherwise be read as HER2
  positive without anyone looking at it. A wrong category changes which
  trials and cohort patients apply; an unknown that is counted does not.
- Documented non-results (`Borderline`, `Equivocal`, `Test not done`,
  `Not applicable`, `Unknown or no information`) count as missing.

## Known limitations

- The wording comes from the public Variable Synopsis for BrCa v1.0-public,
  not from a real file. The ETL counts any receptor cell outside the
  documented list (`DOCUMENTED_VALUES` in `kaplora/genie/values.py`) in the
  QA report, by column and exact text; each one found is a decision to add
  it here, with a test and a version bump, or to leave it missing.
- Open question: IHC 2+ with no ISH result and a negative summary gives
  unknown. A negative summary on a 2+ implies ISH was done and was not
  amplified, which would make it low. Changing this moves patients from
  unknown to low and is a version bump. Pinned as-is by a test.
- HER2 ultralow (IHC 0 with faint staining) is not recoverable from these
  fields; it falls under zero.
- Only diagnosis-time values are used. A later biopsy with a different
  result does not change `patients.subtype`.
- v1 read only the bare words `Positive` and `Negative`; with GENIE's
  wording it would have returned unknown for every patient.
