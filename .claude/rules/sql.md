---
paths:
  - "db/**/*.sql"
---

# SQL conventions

## Files
- `db/NNN_<thing>.sql`, three-digit prefix, applied in order by Postgres's
  initdb.d on first start (Phase 1-2). Schema changes mean
  `docker compose down -v && docker compose up -d`. Alembic replaces this
  in Phase 3; do not introduce it earlier.
- `db/seed/` holds dev data (synthetic patients); initdb.d does not run it.
  Apply with `docker exec -i kaplora-db psql -U kaplora -d kaplora < db/seed/<file>.sql`.
- One table or one closely related group per file, with a leading comment
  stating what the table is for and what cites it.

## Schema
- Postgres 16 with pgvector; use its features (jsonb, text[], GIN, partial
  indexes, materialized views). Do not write MySQL-compatible SQL.
- snake_case names; singular column names, plural table names.
- Every cohort table has `dataset_id` and a foreign key to `datasets`
  with `ON DELETE CASCADE`. Cohort primary keys are `(dataset_id, record_id, ...)`.
- Timing columns are `int` days from index diagnosis and end in `_day`
  (point) or `_days` (duration). No `date` or `timestamptz` except
  `loaded_at`-style bookkeeping.
- Raw source values and derived values are separate columns; derived
  columns are documented as such in a comment.
- Enumerations are `text` with a `CHECK (col IN (...))`, not Postgres enums,
  so adding a value is an `ALTER`, not a type migration.
- Disease-specific data goes in `jsonb` (`subtype`, `outcomes`,
  `attributes`), never as named columns on shared tables.
- Index what the matcher and audit filter on: `(dataset_id, ...)` B-trees and
  GIN on jsonb/array columns. Name indexes `<table>_<purpose>_idx`.
- Versioned reference data (`evidence_records`, `ontology_versions`) is
  immutable: new row + `superseded`, never UPDATE or DELETE. The one
  exception is `ontology_versions.is_current`, which a load flips.

## Review checklist for a new table
- Can every row be traced to a dataset or version? 
- Is anything patient-identifiable? (Must be no.)
- Does it match `docs/stores.md`? If not, update the doc in the same commit.