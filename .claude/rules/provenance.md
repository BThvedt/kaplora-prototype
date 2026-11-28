---
paths:
  - "db/**"
  - "pipeline/**"
  - "api/**"
---

# Provenance and data invariants

These are non-negotiable. Flag any change that would violate one.

- Every cohort row (patients, events, lines, decision_points) carries a
  dataset_id. Every estimate or audit result cites dataset_id,
  ontology_version, and rule versions.
- Raw source values and derived values are stored in separate columns.
  Derivations are pure functions with tests; the raw value is never changed.
- The line-of-therapy rule and endpoint rules live in one module each, used
  by both the ETL and the API decision-point builder. Logic changes bump the
  VERSION constant and get a new dataset load, never an in-place update.
- Published evidence records and ontology versions are immutable. A change
  creates a new version and marks the old one superseded. Nothing is deleted.
- No patient-identifiable data is ever written to a table, a log, a cache
  key, or an error message. Cohort data is de-identified public data only.
  The index patient exists in the request and nowhere else.
- Every number a service returns is adjacent to a reference (evidence record,
  cohort set, method, or rule). A bare number is a schema error.
- Services read Postgres only. Nothing in api/ or pipeline/ calls Drupal or
  an external API at request time.
- Column names from source datasets are never hard-coded in transforms; they
  go through the column map module.
- A change to a rule module updates its docstring and the matching file in docs/rules/ in the same commit.