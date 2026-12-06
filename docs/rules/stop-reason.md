# Stop reason rule

Version: stop-v1. Code: `stop_reason` in
`pipeline/kaplora/rules/stop_reason.py`, called from
`pipeline/kaplora/lines_build.py`. Tests:
`pipeline/kaplora/tests/test_stop_reason.py`. Any change to the logic bumps
`STOP_REASON_RULE_VERSION`, updates the module docstring and this file in
the same commit, and triggers a new dataset load.

## What it is for

`lines.stop_reason`. GENIE records that a regimen was discontinued, not
why, so the reason is inferred from what happened around the end day.
Allowed values: progression, death, ongoing, or NULL (not recorded). The
column also allows toxicity, other and completed for sources that record
them; this rule never produces those.

## Rule

Inputs: the line's start and end day, the days of progression, the death
day and the next line's start day.

1. No end day:
   a. a later line started: NULL (the end is simply missing);
   b. the patient died: death (GENIE leaves the end blank for a drug still
      being given at death);
   c. otherwise: ongoing.
2. Death on or before end day + 30: death. This wins over progression.
3. A progression from max(start day, end day - 30) up to the next line's
   start day, or to end day + 30 when there is no next line (both ends
   included): progression.
4. Otherwise: NULL.
5. An end day before the start day is an error.

What the line builder passes in:

- Progression days are the progressing assessments, imaging or oncologist
  (the same evidence as `pfs_i_or_m`).
- For the adjuvant line (line 0) the advanced-disease day counts as a
  progression, since a relapse has no assessment of its own, but only if
  it is no later than 30 days after the line's end.
- A line dated on or after the death day (a source error) gets NULL.

## Why

- No toxicity or completed: the data cannot tell them apart, and guessing
  from duration would not be trustworthy.
- The 30 days match the "progressed on" window of the decision-point rule
  (`decision-points.md`), so the two agree.
- Death wins over progression because it is the harder fact.
- A progression before the line started is why the line began, not why it
  ended.

## Known limitations

- VERIFY: the 30-day window.
- Rule 3 runs to the next line's start however far away that is. A
  metastatic line stopped for another reason, followed by a long break and
  then a progression before the next line, reads as progression. The
  adjuvant line is protected from this; metastatic lines are not. Revisit
  with the real files, using the QA counts.
- NULL mixes toxicity, completion, patient choice and missing data.
- `death` means died on or soon after the line, not the cause of stopping
  in a clinical sense.
