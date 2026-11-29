# Stores

One Postgres instance, three logical stores, every store versioned. Nothing
downstream reads unversioned data.

## Patient timelines (cohort only; never the index patient)

- `datasets`: one row per load. `source`, `release`, `loaded_at`,
  `line_rule_version`, `endpoint_rule_version`, `ontology_version`,
  `qa_report jsonb`, `notes`. Unique on (source, release, rule versions).
- `patients`: (`dataset_id`, `record_id`) PK. `disease`, `institution`,
  `birth_year`, `sex`, `age_dx`, `stage_dx`, `histology`,
  `subtype jsonb` (derived by the disease module, e.g. `{"hr":"positive","her2":"low"}`),
  `de_novo_metastatic`, `advanced_disease_day`, `sequencing_day`, `death_day`,
  `censor_day`. All days are from index diagnosis. Raw biomarker values are
  NOT columns here; they are `biomarker` events.
- `events`: `event_id`, `dataset_id`, `record_id`, `event_type`, `day`,
  `attributes jsonb`, `provenance`. Types: diagnosis, metastasis,
  local_therapy, treatment_start, treatment_end, assessment, biomarker,
  genomic, lab, death. Indexes: (dataset_id, record_id, day), (dataset_id,
  event_type), GIN on attributes. Contract: `events.md`.
- `lines`: (`dataset_id`, `record_id`, `line_no`) PK. `setting`
  (adjuvant | metastatic), `start_day`, `end_day`, `drug_ids text[]`,
  `class_ids text[]`, `regimen_ids text[]`, `stop_reason`, the four rwPFS
  pairs (`pfs_i`, `pfs_m`, `pfs_i_or_m`, `pfs_i_and_m`, each `_days` and
  `_event`), `outcomes jsonb` for disease-specific endpoints,
  `next_line_start`.
- `decision_points`: one row per (patient, metastatic line start). `as_of_day`,
  `days_since_advanced`, `prior_drug_ids`, `prior_class_ids`,
  `progressed_on_classes`, `prior_line_pfs_days`, `subtype jsonb`,
  `biomarkers_known jsonb`, `met_sites`, `visceral`, `tm_slope_90d`,
  `treated_with_drug_ids`, `outcome_pfs_days`, `outcome_pfs_event`. Plain table
  in Phase 1, materialized view later. This is what the matcher trains on.
  Will also carry a derived menopausal status and its basis
  (`rules/menopausal.md`); the column shape is decided when `db/004`-`006`
  are written.
- `biomarker_state` (later): view answering "what was known about this patient
  on day D": latest result with sample day <= D per marker.

Versioning: new release or changed rule version = new `dataset_id`, loaded
alongside; estimates cite it; old loads kept by default.

## Evidence store (Phase 2)

- `sources`, `snapshots` (immutable raw text, hash, URL, fetched_at),
  `extraction_jobs` (snapshot, model, prompt version, raw output, cost),
  `evidence_records` (versioned, immutable, `supersedes_id`, `status` in
  draft | published | superseded, points at job and snapshot, full JSON body).
- Normalized for the audit: `evidence_arms`, `evidence_endpoints`,
  `evidence_prior_rules` (drug_or_class, setting, required | excluded),
  `evidence_gating` (marker, requirement).
- `evidence_chunks` (Phase 5): text chunks with pgvector embeddings, linked to
  record version and section. Used by explanation and review only; never by
  the audit or estimator.
- Evidence record shape: see `ingestion.md`.

## Ontology

- `drugs`: `drug_id` (slug), `preferred_name`, `rxnorm_cui`, `ncit_code`,
  `synonyms text[]`, `route`, `notes`.
- `concepts`: `concept_id`, `concept_type` (target | pathway | payload_class |
  drug_class | regimen | modality), `name`.
- `edges`: `from_id`, `to_id`, `relation` (targets | in_pathway | has_payload |
  member_of_class | component_of).
- `class_definitions` (later): named trial exclusion classes ("PI3K/AKT/mTOR
  inhibitor", "TOP1-payload ADC", "SERD", "CDK4/6 inhibitor") as saved graph
  queries so expansion is deterministic.
- `ontology_versions`: one row per export; every dataset load and audit cites
  one.
- Mechanism overlap = recursive CTE from two drugs through target, pathway,
  payload, modality edges to fixed depth, returning shared nodes and paths.
- Source of truth: CSVs in `ontology/` in Phase 1; Drupal from Phase 2,
  exporting to the same CSV columns / tables.

## Cross-store keys

`drug_id` is the universal foreign key (`lines.drug_ids`,
`evidence_prior_rules.drug_or_class`, `decision_points.prior_drug_ids`).
Biomarker and gene names use one controlled vocabulary shared by `biomarker`
events and `evidence_gating`.

## Access per service

| Service | Reads |
|---|---|
| Decision-point builder | ontology |
| Applicability audit | evidence normalized tables, ontology |
| Cohort matcher | decision_points, ontology |
| Test suggester | biomarker_state, evidence_gating |
| Explanation layer | evidence_chunks, filtered to records the audit returned |

Each gets a read-only DB role for its tables once there is an API.

## Postgres vs MySQL

Postgres for the stores: JSONB with GIN, arrays, pgvector, materialized views,
transactional DDL. Drupal gets its own MariaDB. Never start on MySQL intending
to migrate.
