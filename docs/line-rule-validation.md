# Line-rule validation

How our lines of therapy (`rules/lines.md`, lot-v1) are checked against the
source, and what was found. Results are filled in from the first real
GENIE BPC load (step 11); until then only the method is here.

## Why not "against the genieBPC package"

The roadmap first said to validate the line rule against the genieBPC R
package. genieBPC (2.2.0) has no lines of therapy. It orders regimens
within a cancer (regimen 1, 2, 3...), and those regimens are curated in the
source data, not computed by the package. The only boundary rule stated is:
"A break in treatment of ≥8 weeks was used to indicate the end of a
regimen; even if all drugs in the regimen were re-initiated 8+ weeks later,
this was considered a new regimen." Our loader already reads that curated
order as `regimen_number`, so running genieBPC would give back the numbers
we load. What can be checked is how our lines relate to that order.

## Method: reconciliation against the curated regimens

`kaplora/genie/line_reconciliation.py`, run on every load (QA report,
`line_reconciliation`). Every regimen of every loaded patient is placed in
one category:

| Placement | Meaning | Expected? |
|---|---|---|
| `adjuvant` | started before advanced disease, so in line 0 | by design (rule 2) |
| `line_start` | the first regimen of a metastatic line | by design |
| `merged_switch` | joined the current metastatic line with no progression between, starting less than 8 weeks after the line's previous regimen ended (or while it ran): a swap or addition | by design (rule 4) |
| `merged_after_break` | joined the current line with no progression between, after a break of 8 weeks or more: BPC counts it as a new regimen, we do not | by design (rules 4 and 5) |

Anything that fits none of these is a structural issue and should never
happen: a regimen in no line, a regimen in more than one line, or a line
whose regimens are not in start order. `regimen_number` out of start order
is reported too, as a source check.

So "line N" equals "regimen N" exactly when a patient has no adjuvant
regimens and no merges. The counts say how often, and why not.

Per-patient listings (to read a sample of merges by hand) are written only
under `data/`, which git ignores: GENIE records are not redistributed.
`cd pipeline && uv run python -m kaplora.genie.line_listing` (add `--dir`
and `--out` for real files) writes one row per regimen: start, end, line
and placement. It refuses a path outside `data/`.

Synthetic coverage: SYN-G15 (swap without progression, `merged_switch`),
SYN-G06 (capecitabine restarted after a 120-day break,
`merged_after_break`), and the adjuvant cases.

## Not checked here

- Whether our reader reads the same regimens and drugs as genieBPC's
  reader. Worth one run on real data with R; optional (`open-items.md`).
- Whether a merge was clinically right (a toxicity swap vs a silent
  progression with no assessment recorded). That needs the advisor and a
  sample of cases.

## Results

Pending the real files (step 9).
