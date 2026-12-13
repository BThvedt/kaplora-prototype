# Ingestion

Two paths with different trust models.

## Cohort ETL (deterministic, no LLM)

Source files → column map → disease module → rules → Postgres.

- Column names are never hard-coded in transforms; they go through
  `pipeline/kaplora/genie/columns.py`. Entries marked VERIFY must be checked
  against real CSV headers before a full load.
- Steps per patient: derive subtype via `diseases.get(disease).derive_subtype`;
  compute `advanced_disease_day`; emit events (diagnosis, biomarkers at day 0,
  metastasis sites with days, treatment start/end per drug per regimen,
  imaging and med-onc assessments with `progressing`, genomic events with
  sample day and specimen, tumor-marker labs, death); resolve drug names to
  ontology ids (unresolved → `unresolved:<slug>`, counted); run
  `assign_lines`; run `rw_pfs` for each metastatic line under all four
  definitions; build `decision_points`.
- Each load writes a `datasets` row with rule and ontology versions and a QA
  report: counts by subtype and stage, HER2-low n, lines per patient, median
  follow-up, redaction cases, unresolved drug names, undefined outcomes,
  patients skipped (multiple index breast cancers, missing diagnosis day).
  Genomic: events by specimen, events with nothing found, alterations by
  kind, patients per alteration (to compare with known frequencies);
  unplaceable samples are counted as issues.
- A human signs off on the QA report; the dataset version is pinned.
- Validation: reconcile line assignment against the source's curated
  regimen order on every load; results and method in
  `docs/line-rule-validation.md` (genieBPC defines no lines to compare with).

## Evidence extraction (LLM, schema-bound, reviewed)

Six stages: fetch → snapshot → extract → validate → review → publish.

1. **Fetch.** Scheduled, incremental by change (`lastUpdatePostDate`,
   label `set_id`/`effective_time`, saved literature queries). Manual
   paste path for conference abstracts.
2. **Snapshot.** Every fetched document stored raw and immutable with URL,
   fetch time, content hash. Same hash = skip; new hash = new snapshot
   version and new extraction job. Nothing downstream reads the live source.
3. **Extract.** Two calls: a structured-output call against the evidence
   record schema (malformed JSON rejected before parsing), then a
   verification call that sees source plus extraction and lists
   disagreements as flags. Every field carries a verbatim `source_span`;
   code string-matches it against the snapshot (whitespace-normalized,
   exact or very high fuzzy ratio); an unmatched span marks the field
   ungrounded and blocks auto-publish. Long documents are chunked by
   section. Drug names are returned as written; ontology resolution and
   class expansion are a post-step in code.
4. **Validate.** Deterministic rules: CI brackets point estimate; arm sizes
   <= enrollment; every drug resolved; every class term expanded; prior-rule
   `setting` populated; HER2 category present for breast trials; line setting
   present for metastatic trials; PFS assessment method present; cross-source
   agreement (registry results vs label). Failures attach as flags with
   severity; blocking flags prevent auto-publish.
5. **Review.** Drupal content moderation: draft → needs review → published →
   superseded. Priority: label change > results posted > eligibility
   amendment > new abstract; records for drugs with no existing record jump
   the line. Review screen: source with grounded spans highlighted, record as
   editable form with inline flags, diff against the published version for
   re-extractions. Actions: approve, approve with edits, reject with reason,
   defer. Every edit stored as (field, model_value, human_value); these become
   the evaluation set. Auto-publish, only after gold-set accuracy is known,
   for grounded, high-confidence, unflagged low-risk fields (phase, sponsor,
   enrollment, dates); efficacy numbers, exclusion lists and gating always get
   a human.
6. **Publish.** New immutable `evidence_records` version; previous marked
   superseded; publish event triggers re-score of cached audits citing the
   record.

## Evidence record shape

```text
evidence_record
  id, version, supersedes_id, status
  source_type: trial_registration | trial_results | fda_label | observational_study | conference_abstract
  source_ref: NCT id | label set_id | PMID | DOI | URL
  snapshot_id, extraction_job_id
  study: name, phase, design (randomized | single_arm | retrospective), n_total,
         arms[] {name, n, regimen (drug ids), role (experimental | control)}
  population: disease, subtype requirements (e.g. hr, her2 category), stage,
              line_setting (first_line | second_plus | any), prior_lines_min/max,
              required_prior[] {drug_or_class, setting, note},
              excluded_prior[] {drug_or_class, setting, note},
              biomarker_gating[] {marker, requirement},
              ecog_max, other_key_criteria[]
  endpoints[]: name (PFS | OS | ORR | rwPFS | TTNT | ...), assessment (investigator | BICR | chart),
               arm, median, ci_low, ci_high, unit, hr, hr_ci_low, hr_ci_high, n_analyzed
  provenance: per-field {value, source_span, confidence}
  reviewer_notes
```

Load-bearing choices: prior-exposure rules are structured (drug-or-class +
setting), not free text, so the audit can evaluate them mechanically; every
field carries span and confidence.

## Evaluation harness

Hand-extract 20-50 records (EMBER-3, INAVO120, TROPION-Breast01,
DESTINY-Breast04/06, retrospective ADC-sequencing abstracts). Score per field:
exact match for numbers and categories, precision/recall for exclusion and
gating lists. Run on every prompt, schema or model change; keep scores in the
repo next to the prompt version. `excluded_prior` is the hardest and most
important field.

## Phase 2 prototype cut

`snapshots` and `extraction_jobs` tables, a ClinicalTrials.gov fetcher for a
hand-picked list of ~20 NCT numbers, one extraction prompt with the schema,
span grounding, the gold set. Drupal review queue once extraction quality is
measured.
