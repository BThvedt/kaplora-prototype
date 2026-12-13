# Roadmap

Sized for one developer, part-time. Phases rather than dates. Each phase ends
with something runnable.

## Phase 0: infrastructure (done once)

Docker Compose with Postgres (pgvector image), GitHub monorepo, `.env`,
`.gitignore`, Claude Code rules. Later: GitHub Actions for tests and type
generation; DigitalOcean (Managed Postgres, one small app/droplet, Spaces for
snapshots); Vercel for `web/`.

## Phase 1: data foundation

Goal: GENIE BPC BrCa v1.0-public in the timeline schema, ontology seeded,
QA report signed off.

- Tables: `datasets`, `patients`, `events`, `lines`, `decision_points`,
  `drugs`, `concepts`, `edges`, `ontology_versions`.
- Disease module `diseases/breast.py` with `derive_subtype` and
  `advanced_disease_day`; disease registry.
- Rules: `rules/lines.py` (lot-v1), `rules/endpoints.py` (rwpfs-v1), tested.
- Ontology seed CSVs: GENIE's cancer-directed drug list plus the current
  HR+/HER2-low landscape, with target/pathway/payload edges. Include
  goserelin, leuprolide and an ovarian-suppression class for the planned
  menopausal rule.
- After inspecting the GENIE headers, move the confirmed presentation keys
  (staging, laterality, surgical response) from "Planned additions" in
  `events.md` into the event contract.
- ETL: HER2-low derivation, advanced-disease anchor, line assignment, per-line
  rwPFS under all four PRISSMM definitions, genomic events with sample timing,
  menopausal status per decision point (`rules/menopausal.md`, planned).
- Reconcile line assignment against the curated regimen order and document
  every difference (`line-rule-validation.md`; genieBPC has no line definition).
- QA report: counts by subtype, HER2-low n, lines per patient, follow-up,
  redaction cases, unresolved drug names, undefined outcomes.

Milestone: a query returning HR+/HER2-low metastatic patients with >=2 lines
and their line-level PFS, with a pinned `dataset_id`.

## Phase 2: evidence extraction and curation

Goal: extraction works measurably on trials; Drupal curates ontology and
evidence.

- Tables: `sources`, `snapshots`, `extraction_jobs`, `evidence_records`,
  normalized `evidence_prior_rules`, `evidence_gating`, `evidence_endpoints`.
- ClinicalTrials.gov v2 fetcher for a hand-picked trial list (DESTINY-Breast04/06,
  TROPION-Breast01, TROPiCS-02, EMERALD, EMBER-3, CAPItello-291, INAVO120,
  SERENA-6, the CDK4/6i trials).
- Extraction: structured output against the evidence record schema,
  verification pass, span grounding, ontology resolution, validation rules.
- Gold set: hand-extracted records for the same trials; per-field scoring in CI.
- Drupal + MariaDB in Compose: ontology content types and vocabularies,
  evidence record content type with paragraphs, content moderation workflow,
  custom review form (source spans, diffs), export to Postgres with
  `ontology_version` / evidence snapshot stamps.

Milestone: `excluded_prior` precision and recall >= 0.9 on the gold set;
a published record for every trial on the list; ontology exported from Drupal.

## Phase 3: audit and first UI

Goal: the three-mismatch demo end to end.

- FastAPI with the provenance envelope; `/evaluate` (builder + audit), `/versions`.
- Decision-point builder sharing the rule modules with the ETL; golden-file tests.
- Applicability audit: six checks, four tiers, mechanism-overlap query.
- Next.js: intake form (ontology autocomplete, client-side relative dates,
  derived-decision-point readback), decision view (applicability and trial rows),
  audit drill-down, version footer. Types from the OpenAPI spec.
- Synthetic patient library incl. the three-mismatch case. PWA installable.
- Deploy: API on DigitalOcean, web on Vercel. Alembic replaces initdb.d.

Milestone: three columns, each "outside evidence", with the failing trial clause
one click away. Show it to an oncologist; formalize the advisor relationship.

## Phase 4: cohort matcher

- Hard filters driven by audit output; n threshold with explicit insufficiency.
- Gower weights, weighted Kaplan-Meier, bootstrap intervals, effective n,
  delayed entry at sequencing day.
- Backtest harness (hide the future at each cohort decision point); C-index and
  calibration per dataset version.
- UI: real-world estimate row, method drill-down, matched-patient mini-timelines.

Milestone: a backtest report; estimates where cohorts exist, insufficiency
where they don't.

## Phase 5: tests, explanations, automation

- Test suggester (gating + counterfactual rerun), UI row and drill-down.
- Explanation layer with number-and-caveat verification; `evidence_chunks`
  with pgvector.
- Scheduled ingestion worker: incremental ClinicalTrials.gov, openFDA labels by
  `set_id`, Europe PMC saved queries, manual abstract intake, priority scoring,
  publish events triggering re-score.
- Replay endpoint and replay tests in CI. Tolerance row, print stylesheet,
  feedback capture (hashes and versions only).

Milestone: a label change flows to a changed audit tier with no manual step
except review approval.

## Phase 6: parsing and pilot readiness

- Parsed-records intake behind a feature flag: de-identification pass,
  extraction with grounding, unconfirmed-field review. Enabled only with
  zero-retention LLM terms and, if needed, a BAA.
- Forest-based weights via an R sidecar (grf), compared in the backtest.
- Governance: intended-use statement aligned with the FDA CDS guidance
  (revised January 2026), model card per version, validation summary,
  privacy and security review. Pilot protocol, retrospective cases only.

## Parallel tracks

- Learning: survival analysis and causal inference (Phases 1-4); treatment
  landscape and biology throughout, written into the ontology.
- Advisor: recruit by Phase 3; review ontology and line rule in Phase 4;
  review audit rubric and UI in Phase 5.
- Legal/privacy: LLM vendor terms by Phase 5; de-identification and BAA by
  Phase 6; intended-use statement drafted in Phase 5.

## Component availability

| Component | Phase |
|---|---|
| Timeline and ontology stores, rules, breast disease module | 1 |
| Evidence extraction, evidence store, Drupal curation and export | 2 |
| Decision-point builder, audit, API, UI core, PWA | 3 |
| Cohort matcher, backtesting | 4 |
| Test suggester, explanations, vectors, automated ingestion, replay | 5 |
| Parsed intake, forest weights, governance | 6 |
