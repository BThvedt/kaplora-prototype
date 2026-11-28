# Architecture

Clinician-facing decision support for metastatic cancer. For a patient at a
treatment decision point, show what the evidence does and does not say about
each candidate: trial applicability with reasons, real-world estimates from
matched cohort patients with uncertainty, and tests that would change the
picture. It does not recommend. Every number is traceable to a source and a
version.

## Component map

```mermaid
flowchart TD
    subgraph sources [Public data sources]
        A1[Public cohorts<br/>GENIE BPC, cBioPortal]
        A2[Trials and labels<br/>ClinicalTrials.gov, openFDA]
        A3[Literature<br/>PubMed, abstracts]
    end

    subgraph ingest [Ingestion]
        B1[Cohort ETL<br/>Python, deterministic, versioned]
        B2[Evidence extraction<br/>LLM, schema-bound, span-grounded]
    end

    subgraph cms [Curation - Drupal + MariaDB]
        K1[Ontology editing<br/>drugs, classes, pathways, payloads]
        K2[Evidence review queue<br/>approve, edit, reject]
        K3[Export<br/>JSON:API or Drush, version-stamped]
    end

    subgraph stores [Stores - Postgres + pgvector]
        C1[(Patient timelines<br/>events, lines, decision points)]
        C2[(Evidence store<br/>records, rule tables, vectors)]
        C3[(Ontology tables<br/>drugs, concepts, edges)]
    end

    subgraph services [Estimation services - Python / FastAPI]
        D1[Decision-point builder]
        D2[Applicability audit]
        D3[Cohort matcher]
        D4[Test suggester]
    end

    E[API with provenance<br/>every number traceable]

    subgraph client [Client - Next.js PWA on Vercel]
        F1[Clinician UI<br/>evidence tiers, explanations]
        F2[Patient intake<br/>form or parsed records]
    end

    A1 --> B1
    A2 --> B2
    A3 --> B2
    B1 --> C1
    B2 --> K2
    K1 --> K3
    K2 --> K3
    K3 --> C2
    K3 --> C3
    C1 --> services
    C2 --> services
    C3 --> services
    D1 --> D2
    D1 --> D3
    D2 --> D4
    D3 --> D4
    services --> E
    E --> F1
    F2 --> E
```

## Boundaries that must hold

- **Batch vs request.** The top half (sources, ingestion, curation, stores)
  runs on a schedule and never sees a patient. The bottom half (services, API,
  client) handles one patient per request and persists nothing about them.
- **Services read Postgres only.** Nothing in `api/` or `pipeline/` calls
  Drupal, an LLM, or an external API at request time. Drupal is upstream of
  the stores; its only path in is the version-stamped export.
- **Deterministic cohort path.** Cohort data goes source → ETL → Postgres with
  no LLM. Evidence goes source → LLM extraction → human review → export.
- **Shared rules.** Line-of-therapy and endpoint rules live in one module each
  (`pipeline/kaplora/rules/`), used by the ETL for cohorts and by the
  decision-point builder for the index patient. Same code, same version.
- **Provenance.** Every cohort row carries `dataset_id`; every result cites
  dataset, ontology, rule, and model versions; every number has a reference.
- **No PHI at rest.** Stores hold de-identified public cohorts and published
  evidence. The index patient exists in the request and in the clinician's
  browser, nowhere else.

## Repository layout

```text
kaplora-prototype/
  CLAUDE.md, .claude/rules/     Claude Code instructions
  db/                           numbered SQL (initdb.d in Phase 1-2; Alembic from Phase 3)
  pipeline/kaplora/             ETL, diseases/, rules/, timeline.py, QA
  ontology/                     drugs.csv, concepts.csv, edges.csv (Phase 1; Drupal export later)
  api/                          FastAPI services (Phase 3)
  web/                          Next.js PWA (Phase 3)
  docs/                         this folder
  docker-compose.yml            Postgres now; Drupal+MariaDB Phase 2; api Phase 3; worker Phase 5
```

## Stack

- Postgres 16 with pgvector: Docker Compose locally, DigitalOcean Managed Postgres in production.
- Python 3.11+ managed with uv; FastAPI for services; pytest.
- Next.js on Vercel, installable PWA from the start (service worker never caches API responses or intake data).
- Drupal 11 + MariaDB for curation from Phase 2, on DigitalOcean; own database, exports to Postgres.
- Monorepo; Vercel and DigitalOcean deploy from subdirectories.
