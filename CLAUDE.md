# Kaplora

Clinician-facing decision support for metastatic cancer. For a patient at a
treatment decision point, it shows what the evidence does and does not say
about each candidate treatment: trial applicability with reasons, real-world
estimates from matched cohort patients with uncertainty, and tests that would
change the picture. It does not recommend. Every number is traceable to a
source and a version.

First disease: HR+/HER2-low metastatic breast cancer. Architecture is
disease-agnostic; disease-specific logic lives behind a per-disease module.

## Layout

- db/          numbered SQL, applied by docker-entrypoint-initdb.d (Phase 1-2)
- pipeline/    Python: cohort ETL, line/endpoint rules, QA (Phase 1+)
- ontology/    hand-curated CSVs: drugs, concepts, edges (Phase 1; Drupal later)
- api/         Python/FastAPI estimation services (Phase 3)
- web/         Next.js PWA (Phase 3)
- docs/        architecture diagrams, roadmap, decisions

Folders appear when their phase starts. Do not create them earlier.

## Stack

Postgres 16 + pgvector (Docker Compose locally, DigitalOcean managed in prod).
Python 3.11+ with uv. Next.js on Vercel. Drupal + MariaDB as the curation
layer from Phase 2, upstream of Postgres only; services never call Drupal.

## Current phase

Phase 1: load GENIE BPC BrCa v1.0-public into the timeline schema, seed the
ontology, produce a QA report. See docs/roadmap.md.

## Commands

- docker compose up -d          start Postgres
- docker compose down -v        wipe and recreate (schema changes, Phase 1-2)
- cd pipeline && uv sync --extra dev                   install dependencies
- cd pipeline && uv run pytest                         run tests; database tests
                                                       skip, with a reason, if Postgres is down
- cd pipeline && uv run python -m kaplora.ontology.load   load ontology/*.csv
- cd pipeline && uv run python -m kaplora.genie.synthetic  write synthetic GENIE-shaped
                                                       CSVs to data/synthetic_genie/
- cd pipeline && uv run python -m kaplora.genie.load   load those CSVs (needs the
                                                       ontology loaded first); for real files
                                                       add --dir, --source and --release
- cd pipeline && uv run python -m kaplora.genie.line_listing   per-regimen line reconciliation
                                                       listing, written under data/ only

## Conventions

- All timing is days from index cancer diagnosis. No calendar dates in stores.
- Raw source fields and derived fields are separate columns. Never overwrite raw.
- Rule modules (line of therapy, endpoints) carry a VERSION constant; any logic
  change bumps it.
- Disease-specific logic goes in the disease module registry, never inline.