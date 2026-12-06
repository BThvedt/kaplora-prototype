# Estimation services

Four services, one shared input object, structured output with provenance,
never prose. The LLM explanation layer sits outside and consumes what these
return. FastAPI with Pydantic models; stateless.

## Decision point (shared input)

The index patient rendered in exactly the shape of a `decision_points` row.

```text
decision_point
  as_of_day
  disease, subtype {..}, histology, de_novo_metastatic, advanced_disease_day
  metastatic_sites[], visceral, bone_only
  treatment_history
    adjuvant: [{drug_ids, class_ids, start, end, relapse_during_or_within_12mo}]
    lines: [{line_no, drug_ids, class_ids, start, end, pfs_days, pfs_event,
             best_response, stop_reason}]
    exposures_by_class: {class_id: {ever, last_line_no, progressed_on}}
    endocrine_resistance: primary | secondary | sensitive | unknown   (breast module)
  biomarkers_known: {marker: {value, sample_day, specimen, known_at_as_of}}
  biomarkers_pending[]
  trends: tumor_marker_slope_90d, ecog_current, ecog_trend,
          toxicity_history: [{class_id, grade_max, dose_reduced, discontinued}]
  candidates[]                      regimen ids under consideration
  ontology_version, dataset_version
  completeness: which fields were missing or inferred
```

## 1. Decision-point builder

Deterministic. Same `assign_lines` and `rw_pfs` modules as the ETL. Classifies
drugs through the ontology; rolls up `exposures_by_class` with `progressed_on`
(progression during or within a window after exposure vs stopped for
toxicity); derives disease-specific classifications via the disease module
(breast: ESMO ABC endocrine resistance); resolves `biomarkers_known` with the
sample-day rule; computes trend features. Golden-file tests with hand-written
intake timelines including the three-mismatch case.

## 2. Applicability audit

Pure function: `(decision_point, candidate, [evidence_records]) → audit_result`
per record. Checks, each pass / fail / unknown with a reason:

- disease and subtype match
- line match (`line_setting`, prior-line bounds)
- required prior therapy satisfied
- excluded prior therapy not triggered (class rules expanded through the
  ontology at the current version, which the result records)
- biomarker gating known and matching; pending → unknown, pointer to suggester
- mechanism overlap between every prior drug the patient progressed on and the
  candidate (shared target, pathway, payload, class; walk rule in `stores.md`), weighted by
  progressed-on vs stopped-for-toxicity
- setting sanity vs approved indication

Output: tier (matches | partially matches | outside evidence | contradicted)
from the worst failing check by severity, plus the check list; an optional 0-1
sort score with published weights. An excluded-prior failure or a
progressed-on same-pathway overlap alone puts a record in "outside evidence".
One result per evidence record; the UI shows them side by side.

## 3. Cohort matcher

Three stages, each swappable.

- **Hard filters** (SQL on `decision_points`): same disease and subtype
  (unknown matches with a flag), same setting, line number within ±1, and
  identical status on each exposure class the audit flagged as relevant
  (derived from the audit, not hard-coded). Under threshold (start at 15) →
  "insufficient cohort" with the count; no estimate.
- **Similarity weights.** Prototype: Gower distance with hand-set feature
  weights → kernel weights; Mahalanobis once covariance is known. Production:
  random survival forest proximity weights (`scikit-survival`); causal survival
  forest via `grf` in an R sidecar for treatment-effect estimation.
- **Estimates.** Weighted Kaplan-Meier for rwPFS on the candidate, bootstrap
  intervals (resample cohort, recompute weights and curve), median and
  6/12-month probabilities, raw n and effective n ((Σw)² / Σw²). Weighted
  contrasts between candidates labeled observational with a structured
  confounding caveat. Delayed entry at `sequencing_day`.

Output per candidate: cohort n, n_eff, top-weighted patient ids, curve points,
summaries with intervals, method identifiers (filter rule version, weight
method, bootstrap seed), dataset and ontology versions.

## 4. Test suggester

- **Gating**: label or trial requires a marker the patient lacks; cite the
  gating record.
- **Decision-changing**: for each unknown marker, build two counterfactual
  decision points (positive, negative), rerun audit and matcher, report
  whether tier or ranking changes, with the base rate of a positive result in
  the matched cohort (`biomarker_state`).
- **Resistance-indicating** (exploratory, labeled, never affects ranking):
  markers with mechanistic but unvalidated evidence (TOP1 alterations,
  SLFN11).

Output: ordered suggestions with tier, affected candidates, what changes,
base rate with n, specimen requirement, provenance.

## Plumbing

FastAPI, Pydantic contracts, one endpoint per service plus `/evaluate`
orchestrating builder → audit → matcher → suggester. Stateless; heavy fits
cached per (dataset version, filter signature) only. Libraries: `lifelines`,
`scikit-survival`, `statsmodels`, `numpy`; `grf` via R sidecar later. No deep
survival models at public-data scale.

## Testing

Synthetic patients with known answers; backtest harness hiding the future at
each cohort decision point (C-index, calibration per dataset version);
replay (stored result + versions reproduces bit for bit).
