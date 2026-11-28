# Line-of-therapy rule

Version: lot-v1. Code: `pipeline/kaplora/rules/lines.py`. Tests:
`pipeline/kaplora/tests/test_lines.py`. Any change to the logic bumps the
version, updates the module docstring and this file in the same commit, and
triggers a new dataset load.

## Rule

1. Group `treatment_start` events by their `regimen` attribute. A regimen's
   start is its earliest start day; its end is the latest `treatment_end` for
   that regimen, or None if any of its drugs has no end.
2. A regimen starting before `advanced_disease_day` (or when that is None) is
   adjuvant. All adjuvant regimens merge into one line, numbered 0.
3. The first regimen starting on or after `advanced_disease_day` is line 1.
4. A later regimen starts a new line only if a progressing assessment falls
   strictly after the current line's start day and on or before the new
   regimen's start day. Otherwise it merges into the current line: drugs
   unioned in order of first appearance, end day extended (None dominates),
   regimen id appended.
5. Treatment-free gaps never start a line by themselves.
6. A `treatment_start` missing `drug_id` or `regimen` raises; the loader must
   substitute placeholders before calling the rule.

## Why

- Rule 4 is the clinically important one. A CDK4/6 inhibitor swapped for
  toxicity, or a drug added for tolerability, is the same line to an
  oncologist. Counting it as new would inflate line numbers and shorten
  measured PFS on the earlier line.
- The same-day boundaries follow the usual clinical reading: a scan showing
  progression on the day a new drug starts is why it started; a baseline scan
  on the day a line starts is not progression on that line.
- Adjuvant exposure is kept, not dropped, because "relapsed during or within
  12 months of adjuvant endocrine therapy" is a trial eligibility criterion
  and drives the endocrine-resistance classification.

## Known limitations

- Maintenance after induction chemo merges into the induction line. Fine for
  breast; revisit for diseases with formal maintenance phases (myeloma).
- Progression is taken from assessment events only; lab-defined progression
  is not used. Heme diseases will need a sibling rule.
