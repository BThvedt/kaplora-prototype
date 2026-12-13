# Kaplora design docs

Source of truth for the design. Code follows these; when code and docs
disagree, fix one in the same commit.

| File | What it covers | Read when working in |
|---|---|---|
| architecture.md | component map, data flow, boundaries | anything |
| roadmap.md | phases, milestones, what comes online when | planning |
| open-items.md | what to verify with the advisor, what to check with real GENIE files, what is not built | planning, step 9 |
| data-sources.md | GENIE BPC, cBioPortal, ClinicalTrials.gov, openFDA, literature | pipeline/, ingestion |
| stores.md | Postgres schema: timelines, evidence, ontology | db/, pipeline/, api/ |
| events.md | event contract (required attribute keys per type) | db/, pipeline/, api/ |
| rules/lines.md | line-of-therapy rule lot-v1 | pipeline/kaplora/rules/ |
| rules/endpoints.md | rwPFS rule rwpfs-v1 | pipeline/kaplora/rules/ |
| rules/subtype.md | breast subtype rule breast-subtype-v2 (HR status, HER2 category) | pipeline/kaplora/diseases/ |
| rules/advanced-disease.md | advanced-disease anchor rule adv-v1 | pipeline/kaplora/diseases/ |
| rules/decision-points.md | decision-point rule dp-v1 (prior therapy, progressed on, known as of the day) | pipeline/kaplora/ |
| rules/endocrine-resistance.md | breast endocrine resistance rule endo-res-v1 | pipeline/kaplora/diseases/ |
| rules/marker-slope.md | tumor-marker slope rule tm-slope-v1 | pipeline/kaplora/rules/ |
| rules/stop-reason.md | stop reason rule stop-v1 | pipeline/kaplora/rules/ |
| rules/menopausal.md | menopausal status rule meno-v1 | pipeline/kaplora/diseases/ |
| rules/alterations.md | which genomic calls are stored, rule alt-v1 | pipeline/kaplora/rules/ |
| line-rule-validation.md | line rule reconciled against the curated regimen order; results from real data | pipeline/kaplora/genie/, step 11 |
| ingestion.md | cohort ETL and evidence extraction pipeline, review queue | pipeline/, Drupal |
| services.md | decision point, audit, matcher, test suggester | api/ |
| api.md | endpoints, provenance envelope, replay | api/, web/ |
| intake.md | clinician intake, privacy boundary | web/, api/ |
| ui.md | decision view, evidence tiers, explanations | web/ |
| expansion.md | other cancers, metastasis specifics, heme later | diseases/ |
| decisions.md | dated log of clinical and modeling choices | anything |
