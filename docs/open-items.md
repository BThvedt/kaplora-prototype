# Open items after Phase 1 step 10

Written 2026-12-06, when step 10 (the ETL) was finished against synthetic
GENIE-shaped files. Updated 2026-12-12 for genomic events, also built
against synthetic files. Three lists: what to ask the advisor, what to check
when the real GENIE files arrive (step 9), and what is not built. Strike an
item here when it is settled and record the outcome in `decisions.md`.

## 1. To verify with the advisor or the literature

Each is a named constant or list in the code, marked VERIFY. Changing one
bumps that rule's version and needs a new load.

| Item | Current value | Where | Rule doc |
|---|---|---|---|
| "Progressed on" window: a drug counts as progressed on if it was stopped no more than this long before the progression | 30 days | `PROGRESSED_ON_WINDOW_DAYS`, `kaplora/decision_points.py` | `rules/decision-points.md` |
| Stop-reason window (kept equal to the one above) | 30 days | `STOP_WINDOW_DAYS`, `kaplora/rules/stop_reason.py` | `rules/stop-reason.md` |
| Secondary endocrine resistance: ABC4 wording is implemented; ABC6/7 revised it | 730 / 365 / 183 days | `kaplora/diseases/breast_endocrine.py` | `rules/endocrine-resistance.md` |
| Postmenopausal by age | 60 or over | `POSTMENOPAUSAL_AGE`, `kaplora/diseases/breast_menopausal.py` | `rules/menopausal.md` |
| Premenopausal by age, with no prior chemotherapy | under 40 | `PREMENOPAUSAL_AGE`, same file | same |
| Ovarian suppression counts as recent | ended within 365 days | `SUPPRESSION_RECENT_DAYS`, same file | same |
| What counts as chemotherapy (cytotoxic classes plus ADC payload classes) | 10 classes | `CHEMOTHERAPY_CLASSES`, same file | same |
| Partial overlap of ovarian suppression with an aromatase inhibitor blocks the postmenopausal signal, even if the inhibitor then ran alone for years | strict | same file | same |
| Tumor-marker slope: minimum days between first and last result | 14 days | `MIN_SPAN_DAYS`, `kaplora/rules/marker_slope.py` | `rules/marker-slope.md` |
| Tumor-marker slope: minimum number of results | 2 | `MIN_RESULTS`, same file | same |
| Tumor-marker preference when several qualify | CA15-3, CA27-29, CEA | `TUMOR_MARKERS`, `kaplora/diseases/breast.py` | same |
| HER2 IHC 2+ with no ISH and a "negative" summary stays `unknown` | unknown | `kaplora/diseases/breast.py` | `rules/subtype.md` |
| Mutation classes stored (Splice_Region dropped) | 9 protein-changing classes | `MUTATION_CLASSES_KEPT`, `kaplora/rules/alterations.py` | `rules/alterations.md` |
| Copy-number calls stored | ±2 only | `AMPLIFICATION_AT`, `DELETION_AT`, same file | same |
| Tamoxifen then an aromatase inhibitor is one adjuvant course for timing (2 years counted from the tamoxifen start); the classes name only the drug taken on the relapse day (or the drug that ended last) | pooled timing, last-drug classes | `kaplora/diseases/breast_endocrine.py` | `rules/endocrine-resistance.md` |

## 2. To check when the real GENIE files arrive (step 9)

- Diff real headers against `kaplora/genie/columns.py`; add confirmed names
  to `VERIFIED` (it is empty: every name is documented, not seen).
- Diff real value wording against `kaplora/genie/values.py`: stage,
  receptor, IHC, ISH, HER2 summary, assessment status, marker names
  (`CA15-3`, `CA2729`, `CEA`), units, sex. The QA report's
  `undocumented_value` issues list anything the subtype rule did not
  recognise.
- Drug names: read the QA report's `unresolved_drug` issues and add
  ontology synonyms or `DRUG_NAME_ALIASES` entries. Only one misspelling
  (`Goserlin Acetate`) is known so far. The synthetic tamoxifen wording
  (`Tamoxifen(Nolvadex,Soltamox)` in `values.py`) is a stand-in, not seen
  in the guide: replace it with the real string.
- A metastatic site with no day, or a drug with no start, is dropped with
  an issue (`metastasis_without_day`, `drug_without_start`). Check how often;
  a dropped visceral site understates `visceral`. The synthetic files fill
  `dx_to_dmets_days` and the regimen start from the known days; check
  whether the real files do the same or leave them blank.
- Confirm how `age_dx` is stored (whole years or decimal) and that
  `birth_year` is present in the public release.
- Confirm that a drug still being given at death has a blank end day (the
  stop-reason rule relies on this).
- Confirm that `dx_cpt_rep_days` is the report day and is filled; check the
  QA count `patients_without_sequencing_day`.
- Tumor markers: look at `decision_points_without_tm_slope` and decide the
  two deferred options in `rules/marker-slope.md` (a baseline result from
  outside the 90 days; storing the result count and span).
- Stop reason: look at `lines_by_stop_reason`; decide whether progression
  after a long treatment break should still count for metastatic lines
  (`rules/stop-reason.md`, known limitations).
- Menopausal: look at `menopausal_by_status` and `menopausal_by_basis`;
  a high conflict count would point at a wrong cut-off or a column problem.
- Presentation fields (clinical and pathologic T/N/M, laterality): confirm
  they exist, then move the keys from "Planned additions" in `events.md`
  into the contract and emit them. The column names are already in
  `columns.py`; nothing reads them yet.
- Non-numeric tumor-marker values such as `<2`: they are dropped with an
  issue today; decide whether to keep them as censored values.
- A real source can be loaded once per release; a second load is refused.
- Genomic files: confirm they ship with the BPC release, their names (a
  version suffix?) and the column names in `columns.MUTATION`, `CNA`,
  `FUSION`; check whether the release has `data_sv.txt` instead of
  `data_fusions.txt`. Confirm `dx_path_proc_cpt_days` (specimen day) and
  the `sample_type` wording, including "Local recurrence".
- Panel coverage: confirm `genomic_information.txt` ships with the BPC
  release (if not, take it from the matching main GENIE release), its
  column names (`columns.PANEL_COVERAGE`) and the `includeInPanel` wording.
  Look at `panel_without_coverage` and `alteration_off_panel` issues: any
  count suggests coverage and calls from different releases.
- Genomic QA: look at `undocumented_value` issues for `Variant_Classification`
  and `sample_type`, `copy_number_not_numeric`,
  `genomic_sample_without_report_day` and
  `genomic_sample_without_panel_test`. Check `genomic_events_without_alterations`
  (most events empty means the files did not join) and compare
  `patients_by_alteration` with known frequencies (PIK3CA mutation in
  roughly a third of HR+ patients; ESR1 mutation rare in primaries).

## 3. Not built

- Seeded random bulk of synthetic patients (about 200) for volume in the QA
  report. Optional.
- Known alterations at a decision day (`biomarker_state` view or a
  `decision_points` column): not built.
- Pathology and non-index cancer files are not read.
- Oophorectomy criterion of the menopausal rule: in the doc, not in the
  code, because GENIE has no surgery record.
- `dp-v1` was not bumped while decision points gained the marker slope and
  the disease hooks, because no real load has used it. From the first real
  load on, any such change bumps it.
- Step 11: line reconciliation on real data (`line-rule-validation.md`)
  and a QA run. Optional: one run of the genieBPC R package on the real
  files to check our reader reads the same regimens and drugs (a reader
  check, not a line check; needs R). The milestone query exists (`test_milestone_query` in
  `tests/test_genie_load.py`) and passes on the synthetic load.
