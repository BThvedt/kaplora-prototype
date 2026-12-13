# Alteration rule

Version: alt-v1. Code: `mutation_kept` and `copy_number_kind` in
`pipeline/kaplora/rules/alterations.py`, applied by
`pipeline/kaplora/genie/genomic.py`. Tests:
`pipeline/kaplora/tests/test_alterations.py` and `test_genomic.py`. Any
change to the logic bumps `ALTERATION_RULE_VERSION`, updates the module
docstring and this file in the same commit, and triggers a new dataset load.

## What it is for

Deciding which calls from the genomic files go into a `genomic` event's
`alterations` list (`docs/events.md`). It is a filter on what is stored, not
a judgement of what matters clinically.

## Rule

Inputs: a mutation's MAF `Variant_Classification`, or a sample's copy-number
call for one gene. Fusions are not filtered.

1. A mutation is kept when its class changes the protein: missense,
   nonsense, frameshift deletion or insertion, in-frame deletion or
   insertion, splice site, translation start site, nonstop.
2. Silent, splice region, 3'/5' UTR, 3'/5' flank, intron, intergenic (IGR),
   RNA, lincRNA and targeted-region calls are dropped. So is any wording
   outside the MAF vocabulary.
3. A copy-number call of 2 or more is an amplification; -2 or less is a
   deletion. -1.5, -1, 0 and 1 give no alteration.
4. A copy-number call that is not a finite number raises. Blank and `NA`
   (not assessed) and other text are handled before the rule is called, by
   the GENIE layer.
5. Every fusion row is kept.

## Why

- **Protein-changing mutations only.** The alterations that drive and gate
  treatment in this disease (PIK3CA, ESR1 and AKT1 hotspots; truncating
  PTEN and BRCA1/2) are all in the kept classes. Silent and non-coding calls
  are mostly noise for this use, and a list padded with them is harder to
  read and to match on.
- **No gene list and no oncogenicity filter.** A breast gene list (ESR1,
  PIK3CA, AKT1, PTEN, BRCA1/2, ERBB2...) would give smaller events, but it
  would bake a clinical judgement into stored data, and changing it would
  need a reload. Keeping every protein-changing call leaves "which ones
  matter" to later versioned rules (the applicability audit, Phase 3), which
  can change without touching the load.
- **Splice region dropped.** It is near the exon boundary rather than at the
  splice site, and its effect is usually unknown. Cost: a few real splicing
  changes may be lost.
- **Unknown wording dropped, not kept.** A class we do not recognise cannot
  be judged protein-changing. The ETL counts it as an `undocumented_value`
  issue in the QA report, so new wording is seen and added to `values.py`
  rather than lost silently.
- **Copy number only at ±2.** Targeted panels call single-copy gains and
  losses unreliably (tumor purity and ploidy blur them). ±2 marks
  high-level amplification (ERBB2, CCND1, FGFR1) and loss of both copies
  (PTEN, RB1), which are the clinically used calls. -1.5 is some panels'
  intermediate loss and is not a deep deletion.
- **Fusions unfiltered.** They are rare, few per sample, and usually
  meaningful when present.

## Known limitations

- VERIFY: the kept mutation classes (especially Splice_Region) and the ±2
  thresholds, with the advisor and against the real files.
- Kept does not mean pathogenic: most missense calls in large genes are of
  uncertain significance. Nothing here says which are drivers.
- Panel gene coverage is in the `panels` table, one gene list per panel: a
  panel that tests a gene for mutations but not for copy number or fusions
  looks the same as one that tests all three.
- Tumor-only sequencing: a kept BRCA1/2 mutation may be germline or somatic.
