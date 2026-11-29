# Event contract

The `events` table is the patient timeline: one row per thing that happened
on a day. `day` is days from the index cancer diagnosis (negative allowed).
`attributes` holds type-specific keys. This file is the contract the cohort
ETL and the intake builder both honor.

| event_type      | required keys | optional keys |
|-----------------|---------------|---------------|
| diagnosis       | stage | histology, grade |
| metastasis      | site, status (new / progressing / treated / stable) | laterality |
| local_therapy   | site, modality (radiation / surgery / ablation) | intent |
| treatment_start | drug_id, regimen | setting (adjuvant / metastatic), dose |
| treatment_end   | drug_id, regimen | stop_reason (progression / toxicity / other / completed) |
| assessment      | source (imaging / med_onc), progressing (bool) | criteria (RECIST / clinical / IMWG ...), status, scan_type, ecog |
| biomarker       | marker, specimen (primary / metastatic / ctDNA / blood) | value, ihc, ish, assay |
| genomic         | sample_id, specimen, alterations (list) | panel, tmb, msi |
| lab             | marker, value, unit | |
| death           | (none) | cause_known (bool) |

Conventions:

- `drug_id` is an ontology id (`ontology/drugs.csv`), never a free-text name.
  Unresolvable source names become `unresolved:<slug>` and are counted in QA;
  redacted investigational drugs become `investigational_redacted`.
- `regimen` is the source dataset's regimen identifier; the line rule groups
  `treatment_start` events by it. A `treatment_start` missing `drug_id` or
  `regimen` makes the line rule raise.
- A `biomarker` event at day 0 with `specimen: primary` is the diagnosis-time
  result. Later results are separate events; "known at day D" means the latest
  event with `day <= D`, and specimen type is kept because a primary-tumor
  ESR1 result is not a post-progression ctDNA result.
- `assessment.progressing` is what the line and endpoint rules read;
  `status` is the source's own wording. `source` must be `imaging` or
  `med_onc` for the PRISSMM PFS variants to work.
- `provenance`: `registry`, `curated`, `derived`; synthetic data uses
  `synthetic`.

## Planned additions: how the disease presented (not yet in the contract)

Proposed optional keys. None needs SQL (`attributes` is jsonb). They move
into the table above when the GENIE headers have been inspected and the
source columns are known; until then neither the ETL nor the intake builder
emits them.

| event_type    | planned optional keys | cohort source |
|---------------|-----------------------|---------------|
| diagnosis     | clin_t, clin_n, clin_m, path_t, path_n, path_m, path_after_neoadjuvant (bool) | GENIE registry staging fields (VERIFY names) |
| diagnosis     | laterality | GENIE registry, if present (VERIFY) |
| local_therapy | response (pCR / residual), for modality surgery | probably intake only; GENIE BPC has no surgery file |

Notes:

- Clinical and pathologic staging get separate keys because one patient can
  have both. `path_after_neoadjuvant` marks ypT/ypN staging, which is not
  comparable to upfront pathologic staging. ypT0 ypN0 is the pCR definition,
  so `response` may turn out redundant where staging is complete.
- The T/N/M keys are raw source values. `stage` (required) stays the one
  source for deriving `patients.de_novo_metastatic`; `clin_m` / `path_m` are
  never used for that, so the three cannot disagree in a derivation.
- Surgery itself is already modeled (`local_therapy`, modality surgery,
  optional intent). Grade and histology are already optional on diagnosis.
- Germline BRCA needs no new key: a `biomarker` event with `specimen: blood`.
  GENIE is tumor sequencing, so it is intake only.
- Not modeled: presentation route and presenting symptom (not in GENIE,
  weakly prognostic), multifocality.
- Menopausal status is not an event key; see `rules/menopausal.md`.
- Endocrine resistance at relapse (relapse on, or within 12 months of
  finishing, adjuvant endocrine therapy) needs no key either: it is derived
  from line 0 end days and `advanced_disease_day`, so the ETL must load
  adjuvant `treatment_end` days.
