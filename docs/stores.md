# Stores

One Postgres instance, three logical stores, every store versioned. Nothing
downstream reads unversioned data.

## Patient timelines (cohort only; never the index patient)

- `datasets`: one row per load. `source`, `release`, `loaded_at`,
  `rule_versions jsonb`, `ontology_version`, `qa_report jsonb`, `notes`.
  `rule_versions` holds every rule version the load used, e.g.
  `{"lines": "lot-v1", "endpoints": "rwpfs-v1", "subtype":
  "breast-subtype-v2", "advanced_disease": "adv-v1", "decision_points":
  "dp-v1", "endocrine_resistance": "endo-res-v1", "marker_slope":
  "tm-slope-v1", "menopausal": "meno-v1", "stop_reason": "stop-v1",
  "alterations": "alt-v1"}`. Unique on (source,
  release, rule_versions). `ontology_version` references
  `ontology_versions`.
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
  `class_ids text[]`, `regimen_ids text[]`, `stop_reason`
  (progression | toxicity | other | completed | ongoing; null = not recorded), the four rwPFS
  pairs (`pfs_i`, `pfs_m`, `pfs_i_or_m`, `pfs_i_and_m`, each `_days` and
  `_event`), `outcomes jsonb` for disease-specific endpoints,
  `next_line_start_day`. A rwPFS pair is null in both columns when the
  outcome is undefined.
- `decision_points`: (`dataset_id`, `record_id`, `line_no`) PK, one row per
  metastatic line start, referencing `lines`. `as_of_day`,
  `days_since_advanced`, `prior_drug_ids`, `prior_class_ids`,
  `progressed_on_classes`, `exposures_by_class jsonb`, `prior_line_pfs_days`,
  `subtype jsonb`,
  `disease_features jsonb`, `biomarkers_known jsonb`, `genomic_known jsonb`, `met_sites`, `visceral`,
  `tm_slope_90d`, `treated_with_drug_ids`, `outcome_pfs_i_or_m_days`,
  `outcome_pfs_i_or_m_event`. Plain table in Phase 1, materialized view
  later, so every column is derived. This is what the matcher trains on.
  - `subtype` here is the patient's subtype as of the decision point: the
    receptor keys from `patients.subtype` plus the derived menopausal status
    and its basis (`rules/menopausal.md`). `patients.subtype` holds
    receptor keys only.
  - `prior_drug_ids` and `prior_class_ids` mean ever, in any setting, and
    include adjuvant treatment. `exposures_by_class` says where: per class,
    `settings` (`adjuvant`, `metastatic`), `last_line_no` and
    `progressed_on`. Trial rules on prior therapy are written per setting.
    `adjuvant` means any treatment before advanced disease; GENIE does not
    separate neoadjuvant.
  - `disease_features` holds disease-specific fields derived at the decision
    point (breast: endocrine resistance, prior CDK4/6i duration bucket,
    adjuvant-to-relapse interval). Allowed values will live in the disease
    module's `validate_features(dict)` (later).
  - The outcome is the imaging-or-oncologist rwPFS of the line that starts
    here; the other three variants stay on `lines`.
- `panels`: (`dataset_id`, `panel_id`) PK, `genes text[]`: the genes each
  sequencing panel in the load covers, one row per panel. Keyed by dataset,
  not by patient (a panel belongs to a release, not to a person), so it is
  the one timeline table without `record_id`. `panel_id` is the `panel` on
  `genomic` events and in `decision_points.genomic_known`; join on it to
  tell "not found" (gene on the panel, no alteration) from "not tested"
  (gene not on the panel).
- `biomarker_state` (later): view answering "what was known about this patient
  on day D": latest result per marker with event day <= D. For genomic
  results the event day is the report day, not the specimen day
  (`events.md`, genomic).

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
- `concepts`: `concept_id`, `concept_type` (target | pathway | payload |
  payload_class | drug_class | regimen | modality), `name`, `notes`. Ids carry
  a type prefix (`pathway:pi3k_akt_mtor`, `payload:deruxtecan`) so a concept
  id can never collide with a drug id.
- `edges`: `from_id`, `to_id`, `relation` (targets | in_pathway | has_payload |
  member_of_class | component_of | has_modality). `to_id` is always a
  concept and has a foreign key to `concepts`; `from_id` is a drug or a
  concept and is checked by the loader. `edges.csv` also has a curation-only
  `notes` column that the loader does not load.
- `class_definitions` (later): named trial exclusion classes ("PI3K/AKT/mTOR
  inhibitor", "TOP1-payload ADC", "SERD", "CDK4/6 inhibitor") as saved graph
  queries so expansion is deterministic.
- `ontology_versions`: one row per load. `version`, `loaded_at`,
  `content_hash` (of the source files), `is_current`, `notes`. Exactly one
  row is current, enforced by a partial unique index on `(is_current) WHERE
  is_current`. Every dataset load and audit records the version string it
  used.
- `drugs`, `concepts` and `edges` hold the current version only and have no
  version column. A load truncates and reloads all three in one transaction
  and flips `is_current`. Older versions are reproduced from the committed
  source files, not from the tables. The only foreign key into these tables
  is `edges.to_id`, so the load truncates all three in a single `TRUNCATE`
  statement. Cohort tables hold drug and class ids without foreign keys; the
  loader and the ETL's QA counts check them.
- Mechanism overlap = recursive CTE from two drugs that follows all
  relations except `has_modality`, max depth 3, and returns every shared node
  once with its type and the shortest path from each drug; the audit ranks
  node types. The longest meaningful chain is three hops (drug → payload →
  payload class → parent class). Deeper walks reach catch-all nodes, and the
  shared set stops meaning mechanism. `has_modality` edges are loaded but not
  walked; they are kept for later use as an audit modifier.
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
