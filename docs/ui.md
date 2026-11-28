# Clinician UI

Lets an oncologist see, in minutes, what the evidence does and does not say
about each option for this patient, with every claim checkable in one click.
Not a recommendation engine; the layout makes that obvious.

## Flow

Intake → decision view → drill-downs (panels, not pages).

## Decision view

One column per candidate, same rows in each:

1. **Applicability.** Audit tier per evidence record (label, registration
   trial, retrospective cohorts) as stacked cards with the tier word and the
   driving reason; visual weight on the worst tier.
2. **Trial evidence.** Median PFS with interval, assessment method, trial
   population in one line. If outside evidence: shown dimmed with a caption
   that it is a ceiling from a different population. Never hidden.
3. **Real-world estimate.** Median with interval, 6/12-month probabilities,
   cohort n and effective n as prominent as the median, small curve with
   band. Under threshold: "insufficient similar patients (n=7)" and nothing
   else.
4. **Tests that would change this.** Gating markers and decision-changing
   markers with what changes if positive vs negative and the base rate.
5. **Tolerance considerations.** Class overlap with toxicity history, route,
   ECOG requirements.

Columns are not ranked by default (clinician's entry order; optional sort by
tier; sort by estimated PFS only for candidates with a real-world estimate,
labeled observational).

## Tiers as a visual language

Four tiers, one word + icon + colorblind- and grayscale-safe color, used
identically everywhere; definitions one click from every badge.

## Drill-downs

- Audit badge → check list with the patient fact, the record clause, the
  mechanism-overlap path, the quoted source span and registry link.
- Trial number → evidence record version with extraction provenance.
- Real-world median → filters, weighting, dataset version and caveats, top
  matched patients as de-identified mini-timelines.
- Test suggestion → the two counterfactual results side by side.
- Footer: version block from the envelope, copyable into a note.

## Explanations

The LLM writes prose in one place: a collapsible "In plain terms" summary per
candidate, generated from the structured result and retrieved evidence chunks.
Checked before display: every number appears in the structured result; every
caveat code is mentioned; otherwise the summary is not shown. Citations are
envelope reference ids. Descriptive tone; no "should".

## What it never does

No single score per candidate; no ranking without intervals; no estimate
without n and n_eff; no hiding of trial numbers; no unverified prose; no
stored patient data.

## Implementation

Next.js, types from the OpenAPI spec, CSS grid columns with sticky row
headers, inline SVG curves, print stylesheet, PWA whose service worker caches
the app shell, ontology lookups and synthetic patients but never `/evaluate`
or `/intake` responses. Feedback control stores `inputs_hash`, versions and
free text only.
