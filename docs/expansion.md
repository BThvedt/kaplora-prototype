# Expansion to other cancers

## Already disease-agnostic

Timeline schema, line and endpoint rule interfaces, decision-point shape,
ontology graph, evidence record, audit, matcher, API envelope, UI pattern.
GENIE BPC uses the same PRISSMM structure for NSCLC, colorectal, prostate,
pancreatic and bladder cohorts.

## Isolated behind the disease module

`pipeline/kaplora/diseases/<disease>.py`, found via `diseases.get(name)`:
- `derive_subtype(...) -> dict` (breast: hr, her2; lung: egfr, alk, kras,
  pdl1; prostate: castration sensitivity; colorectal: msi, ras, braf,
  sidedness)
- `advanced_disease_day(stage_dx, dmets_at_dx, first_dmets_day)` (plain
  values, not a source row; breast: `rules/advanced-disease.md`)
- `VISCERAL_SITES`, progression vocabulary, biomarker list
- disease-specific classifications (breast: endocrine resistance)
- hard-filter set hints and risk stratification fields

Per-disease rule registry: `rules/lines` and `rules/endpoints` default to the
solid-tumor implementation; a disease may register a sibling. `lines.outcomes
jsonb` holds disease-specific endpoints beyond PFS.

Cost per solid tumor: a disease module, ontology extension reviewed by a
specialist, column map and QA pass for its cohort, seeded evidence records,
intake configuration. Clinical validation is per disease, every time.

## Metastasis specifics (all solid tumors)

- `metastasis` events carry site, status (new / progressing / treated /
  stable); brain, leptomeningeal, liver, bone-only each change eligibility
  (active/untreated brain mets are a common exclusion).
- `local_therapy` events (radiation, surgery, ablation) with site and modality.
- Progression pattern (new site vs growth; oligoprogression → local therapy,
  same systemic line) recorded on the assessment event.
- Site count and burden as derived features; metastatic-biopsy biomarkers
  preferred over primary when both exist; unknown primary allowed with a
  generic fallback module.

## Hematologic malignancies (later)

Myeloma is the purest version of the problem (triple-class refractory,
BCMA-after-BCMA). Changes needed: lab/marrow-derived response and progression
under named criteria (IMWG, Lugano, ELN, iwCLL) via a per-disease
`derive_responses(events)`; endpoint registry (MRD, depth of response, DoR,
TTNT, EFS, RFS); IMWG line definition and a 60-day `refractory` flag;
transplant and CAR-T as modality classes; risk stratification (R-ISS,
cytogenetics, IPSS-M, ELN) in `subtype`; modality dimension in the
mechanism-overlap query; heavier intake (lab trajectories). Data: MMRF CoMMpass,
Beat AML via access applications, usually needing an institutional sponsor.
