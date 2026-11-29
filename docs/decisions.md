# Decisions log

Clinical and modeling choices, one line each, newest at the bottom. Each is
encoded in a test or a doc; this is the index. Dates are when the decision
was made in design, not necessarily the commit date.

- 2026-11-08 Monorepo. Postgres with pgvector for stores; Drupal gets its own MariaDB.
- 2026-11-09 Drupal is the curation layer (ontology, evidence review) from Phase 2; exports to Postgres; services never call it.
- 2026-11-09 Architecture is disease-agnostic: `disease` column, `subtype jsonb`, per-disease module registry, per-disease rule registry.
- 2026-11-13 Timing is days from index diagnosis, never calendar dates.
- 2026-11-13 Raw biomarker values live in `events`; `patients.subtype` is the only derived subtype representation.
- 2026-11-13 HER2 IHC 3+ is positive even with a negative ISH; the conflict is a data-quality flag.
- 2026-11-13 HER2 2+ without an ISH result is unknown, not low.
- 2026-11-13 IHC missing with summary "negative" is unknown; low vs zero cannot be recovered.
- 2026-11-13 HR positive if ER or PR positive; negative only if both negative; one negative plus one missing is unknown.
- 2026-11-14 lot-v1: a regimen change without documented progression merges into the current line.
- 2026-11-14 lot-v1: a progressing assessment on the day a new regimen starts counts toward the new line; one on the day the current line starts does not.
- 2026-11-14 lot-v1: all adjuvant/neoadjuvant regimens merge into line 0.
- 2026-11-14 lot-v1: missing `drug_id` or `regimen` raises; the loader substitutes placeholders.
- 2026-11-14 rwpfs-v1: event is first qualifying progression or death, whichever is first; a line switch without progression is not an event.
- 2026-11-14 rwpfs-v1: censor day on or before line start makes the outcome undefined; QA counts these.
- 2026-11-28 rwpfs-v1: no event and no censor day makes the outcome undefined, not an error; QA counts these.
- 2026-11-28 rwpfs-v1: a death day on or before line start raises; it is corrupt input, not an undefined interval.
- 2026-11-28 rwpfs-v1: under `pfs_i_and_m` a missing source removes the progression day only; death is still the event.
- 2026-11-28 Menopausal status is recorded as of the decision point, not at diagnosis: it lives in `decision_points.subtype`, not in `patients.subtype`.
- 2026-11-28 Cohort menopausal status is derived only by criteria judged at least 90% reliable, otherwise unknown, with the basis recorded (planned; `rules/menopausal.md`).
- 2026-11-28 The applicability audit uses the menopausal status entered at intake only; the derived cohort value is for matching.
- 2026-11-28 Presentation data (T/N/M, laterality, surgical response) goes in as optional event keys, no new table; keys join the contract only after the GENIE headers are inspected (planned; `events.md`).
- 2026-11-28 Clinical and pathologic staging are separate keys, with a flag for post-neoadjuvant pathologic staging; `stage` remains the only source for de novo metastatic.
- 2026-11-28 Presentation route, presenting symptom and multifocality are not modeled.
- 2026-11-28 Endocrine resistance at relapse is derived from line 0 end days and `advanced_disease_day`, not stored as a key; germline BRCA is an intake-only `biomarker` event with `specimen: blood`.
- 2026-11-28 adv-v1: stage IV with distant metastases at diagnosis anchors advanced disease at day 0, even when a later metastasis day is recorded.
- 2026-11-28 adv-v1: stage IV without distant metastases (locally advanced) is not yet advanced; the anchor is the first distant metastasis day, else none.
- 2026-11-28 adv-v1: unknown metastasis status at diagnosis falls back to the first distant metastasis day, else none.
- 2026-11-28 Breast visceral sites are liver, lung, brain, pleura, peritoneum, adrenal; bone is not visceral.
- 2026-11-28 Ontology tables hold the current version only: a load truncates and reloads `drugs`, `concepts`, `edges` in one transaction; `ontology_versions` tracks loads with a single current row; consumers record the version they used; old versions are reproducible from the committed source files, not the tables. The evidence store will not follow this pattern: evidence records are versioned rows, because the audit cites individual records and a clinician may click back to the exact one.
- 2026-11-28 `datasets.rule_versions jsonb` holds every rule version (lines, endpoints, subtype, advanced_disease), replacing the two named columns; unique on (source, release, rule_versions).
- 2026-11-28 `decision_points.disease_features jsonb` holds disease-specific fields derived at the decision point; the disease module will own `validate_features` so allowed values live in one place.
- 2026-11-28 `decision_points` carries one outcome, imaging-or-oncologist rwPFS, named `outcome_pfs_i_or_m_days` / `_event`; the other variants stay on `lines`.
- 2026-11-28 `edges.to_id` has a foreign key to `concepts` (every relation points at a concept); it is the only foreign key into the ontology tables, so a load truncates `drugs`, `concepts`, `edges` in one statement.
- 2026-11-28 `lines.stop_reason` is progression, toxicity, other, completed or ongoing; null means not recorded (no separate `unknown`).
