"""GENIE BPC BrCa v1.0-public: source value wording.

The words GENIE writes in its cells, as printed in the public Variable
Synopsis and Analytic Data Guide. Like the column names, these are
documented but not yet seen in a real file; exact spacing and case may
differ. Column names live in columns.py, not here.
"""

# stage_dx
STAGE_I = "Stage I"
STAGE_II = "Stage II"
STAGE_III = "Stage III"
STAGE_I_III_NOS = "Stage I-III NOS"
STAGE_IV = "Stage IV"

# ca_bca_er, ca_bca_pr
RECEPTOR_POSITIVE = "Positive/elevated"
RECEPTOR_NEGATIVE = "Negative/normal"
RECEPTOR_UNKNOWN = "Unknown or no information"

# ca_bca_her2ihc_val
IHC_0 = "Score 0"
IHC_1 = "Score of 1+"
IHC_2 = "Score of 2+"
IHC_3 = "Score of 3+"
IHC_NOT_DONE = "Test not done"
IHC_UNKNOWN = "Unknown or no information"

# ca_bca_herish
ISH_POSITIVE = "Positive [amplified]"
ISH_NEGATIVE = "Negative not amplified"
ISH_EQUIVOCAL = "Equivocal"
ISH_NOT_DOCUMENTED = "Not documented in medical record"

# ca_bca_her_summ
HER2_SUMMARY_POSITIVE = "Positive/elevated/amplified"
HER2_SUMMARY_NEGATIVE = "Negative/normal within normal limits"
HER2_SUMMARY_UNKNOWN = "Unknown or no information"

# ca_hist_brca
HISTOLOGY_DUCTAL = "Invasive ductal carcinoma"
HISTOLOGY_LOBULAR = "Invasive lobular carcinoma"

# naaccr_sex_code
SEX_FEMALE = "Female"

# image_overall and md_ca_status share one vocabulary. Only PROGRESSING
# counts as progression for the line and endpoint rules.
STATUS_IMPROVING = "Improving/Responding"
STATUS_STABLE = "Stable/No change"
STATUS_MIXED = "Mixed"
STATUS_PROGRESSING = "Progressing/Worsening/Enlarging"
STATUS_NOT_STATED = "Not stated/Indeterminate"

# image_scan_type
SCAN_CT = "CT"
SCAN_BONE = "Bone Scan"

# drugs_dc_ynu
DISCONTINUED_YES = "Yes"
DISCONTINUED_NO = "No"

# ca_dmets_yn (filled for stage IV only)
DMETS_AT_DX_YES = "Yes"
DMETS_AT_DX_NO = "No - patient is stage IV with no distant metastases"

# dist_mets_<site> flags
MET_PRESENT = "1"
MET_ABSENT = "0"

# drugs_drug_1..5. A redacted trial drug carries this name, and its end
# interval is set equal to its start interval.
INVESTIGATIONAL_DRUG = "Investigational Drug"

# Drug names carry their synonyms in parentheses (data guide, Appendix 2).
# Keyed by our ontology drug_id. Used only to write synthetic files; the ETL
# resolves names through the ontology, not through this table.
DRUG_SOURCE_NAMES: dict[str, str] = {
    "letrozole": "Letrozole(CGS 20267,Femara)",
    "anastrozole": "Anastrozole(Arimidex,ICID1033,ZD1033)",
    "exemestane": "Exemestane(Aromasin,FCE24304)",
    "fulvestrant": "Fulvestrant(Faslodex,ICI182780,ZD9238)",
    "palbociclib": "Palbociclib(Ibrance,PD0332991)",
    "everolimus": "Everolimus(Afinitor,Afinitor Disperz,Certican,RAD001,Votubia,Zortress)",
    "capecitabine": "Capecitabine(Ro091978 000,Xeloda)",
    "goserelin": "Goserlin Acetate(Zoladex,ZDX)",  # sic: the guide's spelling
    # VERIFY: not seen in the guide; a stand-in in the guide's pattern.
    "tamoxifen": "Tamoxifen(Nolvadex,Soltamox)",
    "investigational_redacted": INVESTIGATIONAL_DRUG,
}

# In the guide's drug list but not in ontology/drugs.csv: the ETL should
# emit unresolved:<slug> and count it.
DRUG_NOT_IN_ONTOLOGY = "Toremifene(Farestone)"

# Source metastasis site (columns.MET_SITES) -> our site word. Sites we do
# not name keep the source word.
SITE_FROM_SOURCE: dict[str, str] = {
    "bone": "bone",
    "liver": "liver",
    "pulmonary": "lung",
    "brain_cns": "brain",
    "pleura_and_malignant_pleural_effusion": "pleura",
    "peritoneum_and_malignant_peritoneal_effusion": "peritoneum",
    "adrenal": "adrenal",
    "lymph_nodes": "lymph_nodes",
}

# Every value the Variable Synopsis lists for the receptor columns, keyed by
# logical column name (columns.DIAGNOSIS). A cell outside its set is
# undocumented wording: the ETL counts it in the QA report by column and
# exact text. The subtype rule decides what each value means, not this table.
_NOT_RESULTS = (
    "Not applicable", "Test ordered/results not interpretable",
    "Test ordered/results not in chart", "Test not done", RECEPTOR_UNKNOWN,
)
_ER_PR = frozenset({RECEPTOR_POSITIVE, RECEPTOR_NEGATIVE, "Borderline", *_NOT_RESULTS})
DOCUMENTED_VALUES: dict[str, frozenset[str]] = {
    "er": _ER_PR,
    "pr": _ER_PR,
    "her2_ihc": frozenset({
        IHC_0, IHC_1, IHC_2, IHC_3, "Not applicable",
        "Test ordered/results not in chart", IHC_NOT_DONE, IHC_UNKNOWN,
    }),
    "her2_ish": frozenset({
        ISH_POSITIVE, ISH_NEGATIVE, ISH_EQUIVOCAL,
        "Test ordered, results not in chart", ISH_NOT_DOCUMENTED,
    }),
    "her2_summary": frozenset({
        HER2_SUMMARY_POSITIVE, HER2_SUMMARY_NEGATIVE, "Borderline/equivocal/indeterminant",
        "Not applicable", "Test ordered results not in chart", "Tests not done",
        HER2_SUMMARY_UNKNOWN,
    }),
}

# Source spellings of a drug name (the part before the parenthesis) that the
# ontology does not carry, -> ontology drug_id. For misspellings in GENIE
# itself; a missing real synonym belongs in ontology/drugs.csv instead.
DRUG_NAME_ALIASES: dict[str, str] = {
    "Goserlin Acetate": "goserelin",
}

# tm_type (the breast markers), tm_result_units, sample_type
MARKER_CA15_3 = "CA15-3"
MARKER_CA27_29 = "CA2729"
MARKER_CEA = "CEA"
UNIT_U_PER_ML = "U/mL"
UNIT_NG_PER_ML = "ng/mL"
SAMPLE_PRIMARY = "Primary tumor"
SAMPLE_METASTATIC = "Metastatic recurrence"  # VERIFY
SAMPLE_LOCAL_RECURRENCE = "Local recurrence"  # VERIFY

# sample_type -> our specimen word (docs/events.md, genomic). A local
# recurrence is neither the untreated primary nor a distant metastasis, so it
# maps to unknown; the raw wording stays on the event. A value not listed
# here is undocumented and counted in QA.
SPECIMEN_FROM_SAMPLE_TYPE: dict[str, str] = {
    SAMPLE_PRIMARY: "primary",
    SAMPLE_METASTATIC: "metastatic",
    SAMPLE_LOCAL_RECURRENCE: "unknown",
}

# Variant_Classification (mutations file): the MAF vocabulary. Which of
# these are kept is rule alt-v1 (rules/alterations.py), not decided here. A value
# outside this set is undocumented and counted in QA.
VARIANT_MISSENSE = "Missense_Mutation"
VARIANT_NONSENSE = "Nonsense_Mutation"
VARIANT_SILENT = "Silent"
VARIANT_CLASSES: frozenset[str] = frozenset({
    VARIANT_MISSENSE, VARIANT_NONSENSE, "Frame_Shift_Del", "Frame_Shift_Ins",
    "In_Frame_Del", "In_Frame_Ins", "Splice_Site", "Translation_Start_Site",
    "Nonstop_Mutation", "Splice_Region", VARIANT_SILENT, "3'UTR", "5'UTR",
    "3'Flank", "5'Flank", "Intron", "IGR", "RNA", "lincRNA", "Targeted_Region",
})

# Copy number calls (CNA file), GISTIC-style: -2 deep (two-copy) deletion,
# -1 shallow loss, 0 neutral, 1 gain, 2 high-level amplification. Some
# panels also report -1.5. A blank or "NA" cell means the gene was not
# assessed in that sample.
CNA_DEEP_DELETION = -2.0
CNA_AMPLIFICATION = 2.0
CNA_NOT_ASSESSED: frozenset[str] = frozenset({"", "NA"})

# includeInPanel (panel coverage file). Exact case VERIFY; read case-blind.
INCLUDED_IN_PANEL = "TRUE"
