# Ontology seed: HR+/HER2-low metastatic breast landscape

Source for `ontology/concepts.csv`, `drugs.csv`, `edges.csv`. Every edge
should be explainable in one sentence of mechanism. GENIE-specific drug names
are added after the first ETL run, from the QA report's unresolved list.

## CSV conventions

- `drugs.csv`: `drug_id,preferred_name,rxnorm_cui,ncit_code,synonyms,route,notes`
- `concepts.csv`: `concept_id,concept_type,name,notes`
- `edges.csv`: `from_id,to_id,relation,notes`. `notes` is for curation (the
  one-sentence mechanism, open questions); the loader ignores it and the
  `edges` table has no such column.
- `drug_id` is a slug of the generic name. Brand names, development codes,
  salt forms and biosimilar names go in `synonyms`, pipe-separated, no spaces
  around the pipe. No short abbreviations (TAM, SG, PLD, CTX, CBDCA): they
  are unsafe if matching is ever looser than the whole string. `T-DXd`,
  `Dato-DXd` and `T-DM1` stay; they are unambiguous.
- `rxnorm_cui` and `ncit_code` blank in the first pass.
- Lines starting with `#` are skipped by the loader.
- Relations: `targets`, `in_pathway`, `has_payload`, `member_of_class`,
  `component_of`, `has_modality`.
- `targets` means "acts on", regardless of direction. Goserelin and
  leuprolide are agonists of the GnRH receptor and still `targets` it.
- `member_of_class` runs drug → class, payload → payload class, and
  class → parent class.
- A `notes` value of the form `<thing>: verify` marks a fact to check.

## Concepts

Targets: `target:aromatase`, `target:estrogen_receptor`, `target:gnrh_receptor`,
`target:cdk4_6`, `target:pik3ca`, `target:akt`, `target:mtor`, `target:her2`,
`target:trop2`, `target:parp`

Pathways: `pathway:estrogen_signaling`, `pathway:cell_cycle`,
`pathway:pi3k_akt_mtor`, `pathway:dna_damage_response`

Target → pathway (`in_pathway`): aromatase, estrogen_receptor →
estrogen_signaling; cdk4_6 → cell_cycle; pik3ca, akt, mtor → pi3k_akt_mtor;
parp → dna_damage_response

`target:gnrh_receptor` is in no pathway. GnRH agonists act at the pituitary
and lower ovarian estrogen; that is not estrogen-receptor signaling in the
tumor cell, so goserelin and fulvestrant must not share a pathway.

Payloads: `payload:deruxtecan`, `payload:sn38`, `payload:dm1`

Payload classes: `payload_class:top1_payload`, `payload_class:microtubule_payload`
Payload → class (`member_of_class`): deruxtecan, sn38 → top1_payload; dm1 → microtubule_inhibitor

Modalities: `modality:small_molecule`, `modality:peptide`, `modality:antibody`,
`modality:adc`. Loaded for later use as an audit modifier; the overlap walk
does not follow `has_modality` ("both are small molecules" is not a mechanism
overlap).

Drug classes: `class:aromatase_inhibitor`, `class:serm`, `class:serd`,
`class:oral_serd`, `class:ovarian_suppression`, `class:cdk4_6_inhibitor`,
`class:pi3k_inhibitor`, `class:akt_inhibitor`, `class:mtor_inhibitor`,
`class:parp_inhibitor`, `class:taxane`, `class:anthracycline`,
`class:fluoropyrimidine`, `class:microtubule_inhibitor`,
`class:microtubule_agent`, `class:antimetabolite`, `class:platinum`,
`class:alkylating_agent`, `class:her2_antibody`

Class → parent class (`member_of_class`), each with its mechanism in `notes`:
- `class:taxane`, `class:microtubule_inhibitor`,
  `payload_class:microtubule_payload` → `class:microtubule_agent`. All three
  act on tubulin and arrest mitosis.
- `class:fluoropyrimidine` → `class:antimetabolite`. Fluoropyrimidines are
  pyrimidine analogues.
- `class:oral_serd` → `class:serd`. Oral SERDs degrade ER as fulvestrant
  does. The drugs carry only the `oral_serd` edge and reach `class:serd` at
  depth 2, so an oral SERD can never be added without also being a SERD.

Payload classes are named `*_payload` so they are never mistaken for drug
classes: `payload_class:microtubule_payload` and `class:microtubule_inhibitor`
are different nodes (see `decisions.md`).

## Drugs and edges

### Endocrine
- `letrozole`, `anastrozole`, `exemestane`: targets aromatase; class aromatase_inhibitor; modality small_molecule
- `tamoxifen`: targets estrogen_receptor; class serm; small_molecule
- `fulvestrant`: targets estrogen_receptor; class serd; small_molecule
- `elacestrant`, `imlunestrant`, `camizestrant`: targets estrogen_receptor; class oral_serd (which is a member of serd); small_molecule
- `goserelin`, `leuprolide`: targets gnrh_receptor (agonists); class ovarian_suppression; modality peptide

### CDK4/6
- `palbociclib`, `ribociclib`, `abemaciclib`: targets cdk4_6; class cdk4_6_inhibitor; small_molecule

### PI3K/AKT/mTOR
- `alpelisib`, `inavolisib`: targets pik3ca; class pi3k_inhibitor; small_molecule
- `capivasertib`: targets akt; class akt_inhibitor; small_molecule
- `everolimus`: targets mtor; class mtor_inhibitor; small_molecule

### ADCs
- `trastuzumab_deruxtecan`: targets her2; has_payload deruxtecan; modality adc
- `datopotamab_deruxtecan`: targets trop2; has_payload deruxtecan; modality adc
- `sacituzumab_govitecan`: targets trop2; has_payload sn38; modality adc
- `trastuzumab_emtansine`: targets her2; has_payload dm1; modality adc

### HER2 antibodies
- `trastuzumab`, `pertuzumab`: targets her2; class her2_antibody; modality antibody

### PARP
- `olaparib`, `talazoparib`: targets parp; class parp_inhibitor; small_molecule

### Chemotherapy (class level is enough for the audit)
All have modality small_molecule, including the formulated forms
(`nab_paclitaxel`, `liposomal_doxorubicin`).
- `paclitaxel`, `docetaxel`, `nab_paclitaxel`: class taxane
- `doxorubicin`, `epirubicin`, `liposomal_doxorubicin`: class anthracycline
- `capecitabine`: class fluoropyrimidine
- `eribulin`, `vinorelbine`: class microtubule_inhibitor
- `gemcitabine`: class antimetabolite
- `carboplatin`: class platinum
- `cyclophosphamide`: class alkylating_agent

### Placeholder
- `investigational_redacted`: no edges; notes "GENIE redacts investigational drug names"

## Acceptance check (loader smoke test)

The walk rule is in `stores.md` (Ontology): every relation except
`has_modality`, max depth 3, every shared node returned once. After loading,
the walk must return exactly these shared-node sets:

| Pair | Shared nodes |
|---|---|
| `fulvestrant` ↔ `imlunestrant` | `target:estrogen_receptor`, `pathway:estrogen_signaling`, `class:serd` |
| `elacestrant` ↔ `fulvestrant` | `target:estrogen_receptor`, `pathway:estrogen_signaling`, `class:serd` (depth 2 from elacestrant) |
| `capivasertib` ↔ `inavolisib` | `pathway:pi3k_akt_mtor` |
| `trastuzumab_deruxtecan` ↔ `datopotamab_deruxtecan` | `payload:deruxtecan`, `payload_class:top1_payload` |
| `trastuzumab_deruxtecan` ↔ `sacituzumab_govitecan` | `payload_class:top1_payload` |
| `paclitaxel` ↔ `eribulin` | `class:microtubule_agent` |
| `trastuzumab_emtansine` ↔ `eribulin` | `class:microtubule_agent` (depth 3 from T-DM1) |
| `capecitabine` ↔ `gemcitabine` | `class:antimetabolite` |
| `goserelin` ↔ `fulvestrant` | none |
| `letrozole` ↔ `palbociclib` | none |

The first three rows are the three-mismatch demo cases.