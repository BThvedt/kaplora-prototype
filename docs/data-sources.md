# Data sources

Three feeds, three roles: cohorts give patients to match, trials and labels
give the evidence-record skeleton and applicability rules, literature gives
the thin real-world evidence for sequences no trial has run.

## Public cohorts

### GENIE BPC BrCa v1.0-public (primary cohort)

- Access: Synapse account plus acceptance of the data-use terms. Versioned
  release, not a feed; reload on a new release and pin `dataset_id`.
- Nine CSVs: patient characteristics, index and non-index cancer diagnoses,
  cancer-directed regimens, PRISSMM pathology, imaging, medical oncologist
  assessments, tumor markers, cancer panel tests. Linked by `record_id`
  (same ID as the GENIE genomic data) and `ca_seq`.
- Paired genomic release: GENIE v9.1-consortium, via cBioPortal. Also shipped
  with the BPC release as cBioPortal-format, tab-separated files (mutations
  MAF, wide CNA matrix, fusions), joined to the panel-test file by sample id
  (VERIFY at step 9). Loaded as `genomic` events; see `rules/alterations.md`.
  Panel coverage (`genomic_information.txt`, genes per panel) goes to the
  `panels` table; it may ship only with the main GENIE release.
- No calendar dates; everything is an interval in days, mostly from date of
  birth. Each variable is tagged by provenance (GENIE tier 1, tumor registry,
  EHR curation, derived); carry that tag into `events.provenance`.
- Outcomes: PRISSMM-based PFS in four variants (imaging, med-onc, either,
  both). Dataset PFS is from diagnosis for stage IV and from first distant
  metastasis for stage I-III; we recompute per line from events.
- Subtype: derived `bca_subtype` only splits HR+/HER2-, HR+/HER2+, HR-/HER2+,
  TNBC. Raw HER2 IHC score (0, 1+, 2+, 3+), ISH and summary are in the
  diagnosis dataset; HER2-low is derived from them. Ultralow is not recoverable.
- Investigational drug names and durations are redacted; model as an explicit
  `investigational_redacted` drug node.
- Censoring: use `dob_lastalive_int` (composite of last visit, alive status,
  hospice) as the censor date.
- Known biases (record as dataset metadata): patients aged 18-56 at sequencing,
  sequenced 2013-2018 at DFCI, MSK, VICC, >=2 years possible follow-up,
  pre-ADC era. Left truncation: patients enter the cohort at sequencing, so
  survival fits use delayed entry at `sequencing_day`.
- ECOG is not systematically captured; "energy trend" features come from
  tumor markers, visit density and hospice enrollment until a better source.
- The `genieBPC` R package reads these files but defines no lines of
  therapy, only the curated regimen order (a break of 8+ weeks ends a
  regimen). Our lines are reconciled against that order instead
  (`line-rule-validation.md`).

### cBioPortal

- Genomic half of GENIE BPC (mutations, CNV, fusions) via the REST API.
- Supplementary: MSK-MET (OS, thin treatment detail), METABRIC (mostly early
  stage), general GENIE public release (minimal clinical fields). Use for
  baseline prognosis and biomarker frequencies, not treatment outcomes.

### Not loaded yet

Project Data Sphere (trial control arms, free registration); Vivli, YODA,
Hartwig (application required); Flatiron, Tempus, COTA (commercial). Keep the
schema ready; none is a day-one load. For heme later: MMRF CoMMpass, Beat AML
(dbGaP-style access).

## Trials and labels

### ClinicalTrials.gov API v2

- JSON REST, no key, page-token pagination. Query by condition and
  intervention; filter to interventional phase 2/3; watch `lastUpdatePostDate`.
- Eligibility module is free text (LLM extraction). Results section, when
  posted, is structured: baseline by arm, outcome measures with median/CI,
  adverse events.
- Caveats: results lag publication by a year or more; assessment method
  (investigator vs BICR) must be captured; registration is the plan, mid-trial
  eligibility changes appear only as new versions.

### openFDA drug label endpoint

- JSON over structured product labels; free key. Fields: indications and
  usage (defines on-label line and biomarker requirement), clinical studies,
  dosage and administration. Change detection on `set_id` + `effective_time`.
  A label revision is the highest-priority ingestion event. DailyMed is the
  backup.

## Literature

- PubMed E-utilities or Europe PMC (friendlier API, includes preprints and
  open-access full text). Saved queries per topic (HER2-low real-world,
  sequential ADC, SERD after fulvestrant, PI3K/AKT sequencing). Abstracts are
  the realistic extraction unit.
- Conference abstracts (ASCO, SABCS, ESMO) carry the real-world sequencing
  evidence first and are mostly not in PubMed. No clean API; manual intake
  path (paste URL or text), tagged with lower evidence weight. Sweep after
  each major meeting; tens of abstracts a year for the breast slice.
- NCCN guidelines are licensed: link out; record only a reviewer-entered
  guideline category. ASCO/ESMO guidelines: link rather than copy.

## Source types

Every evidence record carries a `source_type`: trial_registration,
trial_results, fda_label, observational_study, conference_abstract. The audit,
ranking and UI weight them differently.
