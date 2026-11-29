# Ontology seed: HR+/HER2-low metastatic breast landscape

Source for `ontology/concepts.csv`, `drugs.csv`, `edges.csv`. Every edge
should be explainable in one sentence of mechanism. GENIE-specific drug names
are added after the first ETL run, from the QA report's unresolved list.

## CSV conventions

- `drugs.csv`: `drug_id,preferred_name,rxnorm_cui,ncit_code,synonyms,route,notes`
- `concepts.csv`: `concept_id,concept_type,name,notes`
- `edges.csv`: `from_id,to_id,relation`
- `drug_id` is a slug of the generic name. Brand names, abbreviations and
  salt forms go in `synonyms`, pipe-separated, no spaces around the pipe.
- `rxnorm_cui` and `ncit_code` blank in the first pass.
- Lines starting with `#` are skipped by the loader.
- Relations: `targets`, `in_pathway`, `has_payload`, `member_of_class`,
  `component_of`, `has_modality`.

## Concepts

Targets: `target:aromatase`, `target:estrogen_receptor`, `target:gnrh_receptor`,
`target:cdk4_6`, `target:pik3ca`, `target:akt`, `target:mtor`, `target:her2`,
`target:trop2`, `target:parp`

Pathways: `pathway:estrogen_signaling`, `pathway:cell_cycle`,
`pathway:pi3k_akt_mtor`, `pathway:dna_damage_response`

Target → pathway (`in_pathway`): aromatase, estrogen_receptor, gnrh_receptor →
estrogen_signaling; cdk4_6 → cell_cycle; pik3ca, akt, mtor → pi3k_akt_mtor;
parp → dna_damage_response

Payloads: `payload:deruxtecan`, `payload:sn38`, `payload:dm1`

Payload classes: `payload_class:top1_inhibitor`, `payload_class:microtubule_inhibitor`
Payload → class (`member_of_class`): deruxtecan, sn38 → top1_inhibitor; dm1 → microtubule_inhibitor

Modalities: `modality:small_molecule`, `modality:antibody`, `modality:adc`

Drug classes: `class:aromatase_inhibitor`, `class:serm`, `class:serd`,
`class:oral_serd`, `class:ovarian_suppression`, `class:cdk4_6_inhibitor`,
`class:pi3k_inhibitor`, `class:akt_inhibitor`, `class:mtor_inhibitor`,
`class:parp_inhibitor`, `class:taxane`, `class:anthracycline`,
`class:fluoropyrimidine`, `class:microtubule_inhibitor`, `class:antimetabolite`,
`class:platinum`, `class:alkylating_agent`, `class:her2_antibody`

## Drugs and edges

### Endocrine
- `letrozole`, `anastrozole`, `exemestane`: targets aromatase; class aromatase_inhibitor; modality small_molecule
- `tamoxifen`: targets estrogen_receptor; class serm; small_molecule
- `fulvestrant`: targets estrogen_receptor; class serd; small_molecule
- `elacestrant`, `imlunestrant`, `camizestrant`: targets estrogen_receptor; classes serd and oral_serd; small_molecule
- `goserelin`, `leuprolide`: targets gnrh_receptor; class ovarian_suppression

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

After loading, the mechanism-overlap walk must return:
- `fulvestrant` ↔ `imlunestrant`: shared `target:estrogen_receptor`
- `capivasertib` ↔ `inavolisib`: shared `pathway:pi3k_akt_mtor` (via akt → pathway, pik3ca → pathway)
- `trastuzumab_deruxtecan` ↔ `datopotamab_deruxtecan`: shared `payload:deruxtecan`
- `trastuzumab_deruxtecan` ↔ `sacituzumab_govitecan`: shared `payload_class:top1_inhibitor` only
- `letrozole` ↔ `palbociclib`: no shared node