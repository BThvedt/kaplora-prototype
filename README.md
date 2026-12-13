# Kaplora

Clinician-facing decision support for metastatic cancer, starting with
HR-positive, HER2-low metastatic breast cancer. For a patient at a treatment
decision point, Kaplora shows what the evidence does and does not say about
each candidate treatment:

- **Applicability:** would this patient have been eligible for the trials
  behind each drug, and if not, why not
- **Real-world estimates:** progression-free survival in similar patients
  from de-identified public cohorts, with honest uncertainty
- **Tests worth ordering:** biomarker results that would change the picture

It does not recommend treatments. Every number is traceable to a source and
a version, and no patient data is stored.

## Status

**Phase 1 of 6: data foundation.** Built so far:

- Postgres schema for patient timelines (`datasets`, `patients`, `events`,
  `lines`, `decision_points`, `panels`) and the drug ontology
- A hand-curated ontology of the HR+/HER2-low treatment landscape
- A cohort ETL for AACR Project GENIE BPC breast data: subtype, line of therapy,
  real-world PFS, decision points, endocrine resistance, menopausal status,
  tumor-marker trends, genomic alterations per sequenced sample (with panel
  gene coverage and what was known at each decision), and a QA report that
  includes a reconciliation of lines against the source's regimen order

The ETL currently runs on **synthetic GENIE-shaped files**; access to the
real GENIE data is pending. See `docs/open-items.md`.

## Quick start

Needs Docker and [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d                          # Postgres 16 + pgvector
cd pipeline
uv sync --extra dev                           # install dependencies
uv run pytest                                 # run the tests
uv run python -m kaplora.ontology.load        # load ontology/*.csv
uv run python -m kaplora.genie.synthetic      # write synthetic CSVs to data/synthetic_genie/
uv run python -m kaplora.genie.load           # run the ETL into Postgres
```

Inspect the result with `docker exec -it kaplora-db psql -U kaplora -d kaplora`.
Reset the database with `docker compose down -v`.

## Layout

| Path | Contents |
|---|---|
| `db/` | Numbered SQL schema, applied on first Postgres start |
| `ontology/` | Drug, concept and edge CSVs |
| `pipeline/` | Python package `kaplora`: ETL, rules, disease modules, tests |
| `data/` | Generated and downloaded data (not committed) |
| `docs/` | Design documents, rule specs, decision log |
| `api/`, `web/` | FastAPI services and Next.js app (Phase 3; empty) |

## Learn more

- `PROJECT_GUIDE.md`: a full walkthrough of the architecture, concepts and files
- `docs/README.md`: the index of the design documents
- `docs/roadmap.md`: the phases

## Data acknowledgement

This project uses data from AACR Project GENIE; see `attributions.txt` for
the required citation and acknowledgement.
