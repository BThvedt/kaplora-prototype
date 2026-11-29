# Patient intake

The only part of the system that sees a real patient. Output is the same
event schema the cohort uses (`events.md`); nothing about the patient persists.

## Two paths

**Structured form** (Phase 3). Organized as a timeline:
- Diagnosis block: month/year, stage, histology, de novo vs recurrence,
  diagnosis-time biomarkers (HER2 IHC score and ISH as separate fields).
  Planned, optional: clinical and pathologic T/N, laterality (`events.md`).
- Adjuvant block: endocrine therapy and chemo with dates; one toggle for
  "relapsed during or within 12 months of endocrine therapy". Planned,
  optional: surgery with neoadjuvant-or-adjuvant ordering and pathologic
  complete response.
- Metastatic lines: repeating block; drugs via ontology autocomplete (brand
  and generic resolve to one id), start/end, best response, stop reason,
  worst toxicity grade. Chronological order enforced.
- Biomarker results over time: marker, result, sample date, specimen type.
  Includes germline BRCA (specimen blood), which the cohort cannot supply.
- Current state: ECOG now and three months ago, metastatic sites, recent
  tumor markers, menopausal status at the decision point (pre, post, on
  ovarian suppression, unknown), candidates under consideration.

Calendar dates convert to day offsets from diagnosis in the browser before
anything leaves it (dates alone are identifying under HIPAA safe harbor).

**Parsed records** (Phase 6, feature-flagged). Pasted summary, note,
pathology report or PDF → LLM extraction with span grounding → pre-filled form
with every parsed field marked unconfirmed until the clinician reviews it;
nothing runs until confirmed. Before any text reaches a model: client-side or
request-handler de-identification with an established clinical de-id library,
with the redacted text shown to the clinician. Requires zero-data-retention LLM
terms and, if identifiable data could slip through, a BAA. FHIR/mCODE import
is a later phase requiring an EHR integration and a BAA.

## Session model

- No database writes containing patient data; logs never record request
  bodies.
- If a result must survive a refresh: browser session storage, encrypted with
  a client-side key, expiring on tab close.
- Audit logging for the clinician stores a hash of the decision point plus
  versions, never the decision point.

## Validation at intake

Block: overlapping lines without a documented add; progression stop before
start; biomarkers without specimen type; HER2 2+ without ISH. Warn: no ECOG,
no post-diagnosis biomarkers, a candidate identical to a prior line. Show the
derived decision point back in plain terms before running.

## Test-patient mode

Static JSON library of synthetic patients, including the three-mismatch case,
loadable with one click. Development never touches real data.
