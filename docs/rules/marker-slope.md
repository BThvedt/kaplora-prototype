# Tumor-marker slope rule

Version: tm-slope-v1. Code: `marker_slope_or_reason` in
`pipeline/kaplora/rules/marker_slope.py`. Tests:
`pipeline/kaplora/tests/test_marker_slope.py`. Any change to the logic bumps
`MARKER_SLOPE_RULE_VERSION`, updates the module docstring and this file in
the same commit, and triggers a new dataset load.

## What it is for

`decision_points.tm_slope_90d`: whether a blood tumor marker was rising or
falling in the run-up to a treatment decision. GENIE has no systematic
performance status, so this is one of the few trend signals available
(`data-sources.md`).

## Rule

Inputs: the patient's events, the decision day, and the disease's markers
in order of preference (breast: CA15-3, CA27-29, CEA; from the disease
module).

1. Only lab events for the disease's markers are read, with a day from
   decision day - 90 to the decision day, both included. Nothing after the
   decision day is ever read.
2. Results with a zero or negative value are dropped.
3. Markers are never mixed. A marker qualifies with at least 2 results
   whose first and last days are at least 14 days apart.
4. Among qualifying markers the one with the most results is used; ties go
   to the earlier marker in the disease's list.
5. The slope is the least-squares slope of ln(value) against day, times 30:
   a relative change per 30 days. 0.10 is roughly +10% a month; a doubling
   in 30 days is 0.693.
6. No qualifying marker: no slope, with a reason. `span_too_short` if some
   marker had 2 or more results; `one_result` if the best had one;
   `no_results` otherwise. The reason is counted in QA, not stored.

## Why

- The log makes the slope a relative change, so a CA15-3 patient and a CEA
  patient, or two labs with different units, are comparable.
- The minimum span stops extrapolation: two draws 5 days apart that differ
  by 10% (ordinary assay variation) would otherwise read as +57% a month.
- The decision day is included because bloods drawn that morning are part
  of what the oncologist sees. The day after is excluded: that is the
  leakage guard and stays a hard cut-off.
- Zero is dropped because it usually means below detection.

## Known limitations

- A missing slope is not random. Stable patients are often tested about
  every three months, so whether two results fall inside 90 days is close
  to chance for them, while patients someone is worried about are tested
  more often and almost always get a slope. The matcher must treat a
  missing slope as its own category, never as zero.
- The 90-day edge also changes the value: a result at day 91 back is out,
  at day 90 it is in.
- VERIFY: the 14-day minimum span, the 2-result minimum and the marker
  preference order.
- A slope from 2 results is a difference, not a fit; nothing stored says
  how many results or what span a slope came from.

## To revisit when the real GENIE files arrive

Decide these from how often markers were actually drawn in the cohort (the
QA report's `decision_points_without_tm_slope` counts are the first look):

1. Allow one baseline result from outside the window: if only one result
   is inside the 90 days, pair it with the nearest earlier one, up to 180
   days back. Rescues patients on quarterly testing; the cost is that the
   value no longer means strictly 90 days.
2. Store how the slope was made: the number of results and the span in
   days, beside the slope, so the matcher can down-weight thin ones. Two
   more columns on `decision_points`.
