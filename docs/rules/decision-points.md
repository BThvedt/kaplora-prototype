# Decision-point rule

Version: dp-v1. Code: `build_decision_points` in
`pipeline/kaplora/decision_points.py`. Tests:
`pipeline/kaplora/tests/test_decision_points.py`. Class lookup:
`classes_by_drug` in `pipeline/kaplora/ontology/classes.py`. Any change to
the logic bumps `DECISION_POINT_RULE_VERSION`, updates the module docstring
and this file in the same commit, and triggers a new dataset load.

## Rule

A decision point holds what was known about the patient on the day a
metastatic line started, the treatment chosen, and how that line turned out.
Inputs are plain values: the patient's events, the built lines, the
advanced-disease day, the subtype, a drug-to-classes lookup and the
disease's visceral sites.

1. One point per line with `line_no >= 1`; `as_of_day` is the line's start
   day. The adjuvant line (line 0) gets none.
2. Prior lines are all lines before this one, the adjuvant line included.
   `prior_drug_ids` are their drugs in order of first appearance;
   `prior_class_ids` the classes of those drugs (drug and payload classes).
3. Progressed on is per drug. A drug was progressed on in a prior line if,
   on a progression day of that line, the patient had started it and had
   not stopped it more than 30 days earlier (VERIFY). A drug with no
   recorded end counts as still being taken.
4. A metastatic line's progression days are the progressing assessments
   after its start and on or before the next line's start. The adjuvant
   line's one progression day is the advanced-disease day (the relapse).
5. `exposures_by_class`: per class, the settings it was given in
   (`adjuvant`, `metastatic`), the last line it was given in, and whether
   any drug of that class was progressed on. `progressed_on_classes` lists
   the classes where that is true.
6. Known as of the day: metastasis sites and biomarker results with a day
   on or before `as_of_day`; per marker the latest result wins. Nothing
   later is read.
7. `visceral` is true if any known site is in the disease's visceral sites,
   false if sites are known and none is, unknown with no known site.
8. `prior_line_pfs_days` is the imaging-or-oncologist rwPFS of the previous
   metastatic line; empty at line 1. The outcome is that same definition
   for the line starting here.
9. `disease_features` comes from the disease module; empty when no disease
   hook is given.
10. `tm_slope_90d` is the tumor-marker trend as of the day
    (`marker-slope.md`), over the disease's markers.
11. `subtype` is the patient's receptor keys plus keys the disease module
    derives as of the day (breast: menopausal status and its basis,
    `menopausal.md`).
12. `genomic_known` lists every sequenced sample whose report day is on or
    before `as_of_day`, in report-day order: sample id, report day,
    specimen day (when recorded), specimen, panel and the alterations, as
    on the `genomic` event (`events.md`). An empty list means nothing had
    been reported by that day; a sample with an empty alterations list
    means sequenced, nothing found on that panel. Samples are not merged
    into a per-gene answer.

A drug's classes are every drug class and payload class reachable through
`member_of_class` and `has_payload` edges at any depth. The payload itself
is not a class.

## Why

- The matcher trains on these rows, so rule 6 is the leakage guard: a
  metastasis or a ctDNA result found after the line started must not
  describe the patient at the decision.
- Adjuvant drugs count as prior therapy because trial exclusion rules treat
  them that way. The setting is kept per class because those rules are
  written per setting ("no prior CDK4/6 inhibitor in the metastatic
  setting").
- Progressed on is per drug, not per line: under the line rule a switch
  without progression stays in the same line, so a drug dropped early for
  toxicity would otherwise be marked as failed when the progression came
  months later on a different combination.
- Payload classes sit with drug classes because the ADC sequencing question
  (one TOP1-payload ADC after another) turns on the payload.
- Parent classes are included so a rule about SERDs sees an oral SERD.
- `genomic_known` is gated on the report day, not the specimen day: the
  oncologist could not act on a biopsy result that had not come back, so a
  result reported after the line started must not describe the decision.
- Every sample is kept rather than reduced to "gene altered: yes/no",
  because that reduction is a clinical judgement: which sample wins, and
  whether an older finding still counts (an ESR1 mutation found in one
  metastasis is usually still taken as relevant when a later sample misses
  it). That judgement belongs to the audit and matcher rules, which can be
  versioned and changed without a reload.
- It is its own column rather than genes inside `biomarkers_known`: a
  sample with many alterations is a different shape from one value per
  marker, and the matcher reads only `decision_points`
  (`stores.md`, access per service).

## Known limitations

- The 30-day window is a placeholder to check with the advisor.
- `adjuvant` means any treatment before advanced disease; GENIE does not
  separate neoadjuvant.
- The same 30-day test is applied to adjuvant drugs at relapse. That is not
  endocrine resistance, which uses a 12-month window and will live in
  `disease_features`.
- A redacted trial drug has no recorded end, so it always counts as being
  taken; it has no classes, so nothing is attributed to it.
- An unresolved drug name is a prior drug with no classes: an exposure the
  class lists cannot see. QA counts unresolved names.
- `disease_features` comes from the disease module's `decision_features`
  hook, which is handed the subtype, the advanced-disease day and the prior
  lines as plain values (breast: `endocrine-resistance.md`).
- `genomic_known` does not itself say which genes were tested: join each
  sample's `panel` to the `panels` table (`stores.md`) to tell "not found"
  from "not tested". Coverage is one gene list per panel, not per
  alteration kind.
- Every earlier metastatic line ended in a progression by construction of
  the line rule, so "progressed on" cannot be false for a whole line, only
  for individual drugs in it.
