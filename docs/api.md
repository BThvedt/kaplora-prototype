# API with provenance

Thin layer over the services. Its one job beyond routing: every number in a
response answers "where did this come from, and can you show me again?"

## Surface (path-versioned, /v1/)

- `POST /evaluate`: decision point (or intake timeline) → full composite:
  audits per candidate per record, matcher estimates, test suggestions,
  provenance envelope.
- `POST /audit`, `POST /match`, `POST /suggest-tests`: individual services.
- `POST /intake/parse`: records parser; feature-flagged until privacy
  prerequisites are met (Phase 6).
- `GET /evidence/{record_id}/{version}`, `GET /cohort/patient/{dataset}/{record_id}`:
  lookups for citation and matched-patient drill-downs.
- `GET /versions`: active dataset, ontology, evidence snapshot, model versions.
- `POST /replay`: envelope versions + original decision point → recompute and
  diff (Phase 5).

OpenAPI spec is generated from the Pydantic models and published; `web/`
generates its types from it.

## Provenance envelope

```text
response
  request_id, computed_at
  versions
    dataset_id, ontology_version, evidence_snapshot_id
    rule_versions: {line_of_therapy, endpoint_definition, audit_rubric}
    model_versions: {weighting_method, bootstrap_seed, parser_model?}
    service_version (git sha)
  inputs_hash                      hash of the decision point, never the decision point
  results
    audits[]     {candidate, evidence_record_ref, tier, checks[]}
    estimates[]  {candidate, cohort_n, n_eff, curve[], summary, method_ref, matched_patient_refs[]}
    tests[]      {marker, tier, affected_candidates[], base_rate {value, n, ref}}
  references[]   ref_id → {type: evidence_record | cohort_patient | ontology_edge | rule | dataset, id, version, display}
  caveats[]      structured codes with the refs they apply to
```

Rules: every number is adjacent to a `ref` or `method_ref` (a bare number is
a Pydantic validation error); references are resolved ids plus versions, never
names; caveats are codes (`OBSERVATIONAL_CONTRAST`, `COHORT_PREDATES_DRUG`,
`LEFT_TRUNCATED`, `BIOMARKER_UNKNOWN_AT_DECISION`, ...), not prose, so the UI
renders them consistently and the explanation layer cannot soften them.

## Statelessness and privacy

No patient data written anywhere. Logs: request id, endpoint, timings,
version block, result sizes, error class, `inputs_hash`. Never bodies. Error
responses never echo input fields. Cache keys contain class-level flags and
line numbers only; verify nothing in a key could reconstruct a patient.

## Error model

Insufficient cohort, unresolvable drug name, candidate with no evidence
records: successful responses with explicit codes. 4xx: malformed decision
point with field-level messages. 5xx: real failure; partial results are
never returned as complete (if the matcher fails, the estimate section is
absent and says why).

## Replay

Old versions must stay resolvable: superseded records, prior ontology
snapshots, prior dataset loads. Replay runs in CI on fixed synthetic decision
points; a diff means a version wasn't pinned or there is nondeterminism.

## Auth

Pilot: per-clinician keys or OIDC, a role for parser access and matched-patient
detail, rate limiting. Institutional SSO later.
