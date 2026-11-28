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
