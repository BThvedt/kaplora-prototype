# Real-world PFS rule

Version: rwpfs-v1. Code: `pipeline/kaplora/rules/endpoints.py`. Tests:
`pipeline/kaplora/tests/test_endpoints.py`.

## Rule

For a line starting on day S, under one of four definitions:

1. Progression days are `assessment` events with `progressing: true`, split by
   `source`. `pfs_i` uses imaging only; `pfs_m` uses med_onc only;
   `pfs_i_or_m` uses either; `pfs_i_and_m` uses the later of the first imaging
   and first med_onc progression after S, and has no progression event if
   either source is missing.
2. The event day is the first qualifying progression strictly after S, or the
   death day, whichever is earlier.
3. If an event day exists and is on or before the censor day (or there is no
   censor day): days = event - S, event = true.
4. Otherwise, if the censor day is after S: days = censor - S, event = false.
5. If the censor day is on or before S: days = None, event = None (undefined;
   counted in QA).
6. The next line's start does not truncate the interval. A switch without
   progression is not an event.
7. An unknown definition name raises.
8. If there is no event day and no censor day: days = None, event = None
   (undefined; counted in QA).
9. A death day on or before S raises: a line cannot start on or after the day
   of death.

## Why

- Death counts as an event because PFS is progression or death, whichever is
  first. Excluding death would overstate PFS for patients who died without a
  documented progression.
- The four definitions mirror the PRISSMM variants in GENIE BPC so results
  can be compared with the literature, which most often uses
  imaging-or-oncologist. Store all four per line; report one.
- Not truncating at the next line avoids treating a toxicity switch as
  censoring, which would bias first-line PFS downward.
- Under `pfs_i_and_m`, a missing source removes the progression day only.
  Death still counts as the event, for the same reason as above.
- No event and no censor day is undefined rather than an error, so one
  patient without follow-up does not stop a load; QA counts it with the
  rule 5 cases.
- Death on or before line start raises because it is corrupt input, not a
  clinical case. Returning undefined would hide a data error among ordinary
  undefined intervals, and a zero or negative PFS must never reach a table.

## Known limitations

- Real-world progression is not RECIST; rwPFS is not interchangeable with
  trial PFS and the UI must label it.
- No lab-defined progression (tumor markers, M-protein) yet.
