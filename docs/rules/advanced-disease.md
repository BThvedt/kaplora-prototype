# Advanced-disease anchor rule

Version: adv-v1. Code: `advanced_disease_day` in
`pipeline/kaplora/diseases/breast.py` (reached through `diseases.get`).
Tests: `pipeline/kaplora/tests/test_breast_module.py`. Any change to the
logic bumps `ADVANCED_DISEASE_RULE_VERSION`, updates the function docstring
and this file in the same commit, and triggers a new dataset load.

## Rule

Inputs are plain values, not a source row: `stage_dx`, `dmets_at_dx`
(distant metastases at diagnosis: true, false or unknown), and
`first_dmets_day` (day of the first distant metastasis, from index
diagnosis). Output is the day the disease became advanced, or None if never.

1. Stage IV with distant metastases at diagnosis: 0, even if
   `first_dmets_day` is also set (a later day is a second site, not the
   anchor).
2. Stage IV with `dmets_at_dx` false (locally advanced): not yet advanced;
   `first_dmets_day` if present, else None.
3. Any other stage, or stage missing: `first_dmets_day` if present, else None.
4. `dmets_at_dx` unknown: `first_dmets_day` if present, else None.

## Why

- This day is what the line rule uses to split adjuvant regimens (line 0)
  from metastatic lines, so it decides where line 1 starts.
- De novo stage IV anchors at diagnosis because the disease was metastatic
  from day 0; a later recorded metastasis is a new site.
- GENIE allows "stage IV with no distant metastases". Those patients are
  locally advanced, and treating them as metastatic from day 0 would count
  curative-intent treatment as line 1.
- An unknown metastasis status falls back to a recorded metastasis day
  rather than assuming day 0, so line 1 is never anchored on a guess.

## Known limitations

- Stage IV is recognized by an exact match on "stage iv" after trimming and
  lower-casing. The public Variable Synopsis lists the value as `Stage IV`;
  confirm against the real files, since a value such as "Stage IVA" would
  not match.
- A non-stage-IV patient with `dmets_at_dx` true is contradictory input.
  Rule 3 applies and nothing raises; QA should count these.
- A negative `first_dmets_day` (metastasis recorded before the index
  diagnosis) is returned as given.
- `datasets` does not yet record this rule's version alongside the line and
  endpoint rule versions.
