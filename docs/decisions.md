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
