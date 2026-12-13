"""GENIE BPC BrCa v1.0-public: file names and source column names.

The only place a GENIE column name is written. Transforms look a column up
by its logical name (the dict key), never by the source name (the value).

Source: the public Analytic Data Guide and Variable Synopsis for BrCa
v1.0-public. Every name here is documented but has not yet been seen in a
real file header. When real files arrive (roadmap step 9), add each
confirmed source name to VERIFIED and fix any that differ.

Only the columns the ETL reads are listed, not the full set. Source values
(such as "Score of 1+") are not column names and do not belong here.
"""

# Source column names confirmed against a real file header. Empty until step 9.
VERIFIED: frozenset[str] = frozenset()

FILES: dict[str, str] = {
    "patient": "patient_level_dataset.csv",
    "diagnosis": "cancer_level_dataset_index.csv",
    "diagnosis_non_index": "cancer_level_dataset_non_index.csv",
    "regimen": "regimen_cancer_level_dataset.csv",
    "pathology": "pathology_report_level_dataset.csv",
    "imaging": "imaging_level_dataset.csv",
    "med_onc": "med_onc_note_level_dataset.csv",
    "tumor_marker": "tm_level_dataset.csv",
    "panel_test": "cancer_panel_test_level_dataset.csv",
    # The genomic half: cBioPortal format, tab-separated (VERIFY names; the
    # release may add a version suffix such as data_CNA_<release>.txt).
    "mutations": "data_mutations_extended.txt",
    "cna": "data_CNA.txt",
    "fusions": "data_fusions.txt",
    # Panel coverage. May ship only with the main GENIE release, not with
    # BPC (VERIFY at step 9).
    "panel_coverage": "genomic_information.txt",
}

# One row per patient. The two *_from_birth intervals are the only ones the
# ETL re-anchors, by subtracting DIAGNOSIS["diagnosis_day_from_birth"].
PATIENT: dict[str, str] = {
    "record_id": "record_id",
    "institution": "institution",
    "birth_year": "birth_year",
    "sex": "naaccr_sex_code",
    "index_cancer_count": "n_cancers_index",
    "death_day_from_birth": "hybrid_death_int",
    "last_alive_day_from_birth": "dob_lastalive_int",
}

# One row per index cancer; ca_seq tells cancers of one patient apart.
DIAGNOSIS: dict[str, str] = {
    "record_id": "record_id",
    "cancer_seq": "ca_seq",
    "diagnosis_day_from_birth": "dob_ca_dx_days",
    "age_dx": "age_dx",
    "stage": "stage_dx",
    "histology": "ca_hist_brca",
    "grade": "ca_grade",
    "er": "ca_bca_er",
    "pr": "ca_bca_pr",
    "her2_ihc": "ca_bca_her2ihc_val",
    "her2_ish": "ca_bca_herish",
    "her2_summary": "ca_bca_her_summ",
    "source_subtype": "bca_subtype",  # GENIE's own; kept raw, never used to derive
    "distant_mets_at_dx": "ca_dmets_yn",  # stage IV only
    "first_distant_met_day": "dx_to_dmets_days",  # stage I-III only
    # How the disease presented (planned keys in docs/events.md).
    "clin_t": "ca_clin_t_stage",
    "clin_n": "ca_clin_n_stage",
    "clin_m": "naaccr_clin_m_cd",
    "path_t": "ca_path_t_stage",
    "path_n": "ca_path_n_stage",
    "path_m": "naaccr_path_m_cd",
    "path_after_neoadjuvant": "ca_tx_pre_path_stage",
    "laterality": "naaccr_laterality_cd",
}

# Distant metastasis: one flag and one day column per site. Fill {site} from
# MET_SITES. For stage IV these also cover sites present at diagnosis, so the
# ICD-O-3 site-code columns (ca_first_dmets1..10) are not read.
MET_SITES: tuple[str, ...] = (
    "abdomen", "adrenal", "bone", "bone_marrow", "brain_cns", "breast",
    "head_and_neck", "liver", "lymph_nodes", "other", "pelvis",
    "pericardial_and_malignant_pericardial_effusion",
    "peritoneum_and_malignant_peritoneal_effusion",
    "pleura_and_malignant_pleural_effusion",
    "pulmonary", "skin", "thorax",
)
DIAGNOSIS_PER_SITE: dict[str, str] = {
    "site_flag": "dist_mets_{site}",
    "site_day": "dx_to_dist_mets_{site}_days",
}

# One row per regimen, up to five drugs each. Days are from the diagnosis of
# the cancer the regimen belongs to (ca_seq).
REGIMEN: dict[str, str] = {
    "record_id": "record_id",
    "cancer_seq": "ca_seq",
    "regimen_number": "regimen_number",
    "discontinued": "drugs_dc_ynu",
    "regimen_start_day": "dx_reg_start_int",
    "regimen_end_day": "dx_reg_end_all_int",
}
DRUG_SLOTS: range = range(1, 6)
REGIMEN_PER_DRUG: dict[str, str] = {  # fill {slot}
    "drug_name": "drugs_drug_{slot}",
    "drug_start_day": "dx_drug_start_int_{slot}",
    "drug_end_day": "dx_drug_end_int_{slot}",
    "drug_end_or_last_given_day": "dx_drug_end_or_lastadm_int_{slot}",
}

# Imaging, med-onc and tumor-marker days are from the patient's FIRST index
# cancer, not from a given ca_seq. Same thing for single-index patients.
IMAGING: dict[str, str] = {
    "record_id": "record_id",
    "scan_day": "dx_scan_days",
    "scan_type": "image_scan_type",
    "cancer_evidence": "image_ca",
    "status": "image_overall",
}

MED_ONC: dict[str, str] = {
    "record_id": "record_id",
    "visit_day": "dx_md_visit_days",
    "cancer_evidence": "md_ca",
    "status": "md_ca_status",
}

TUMOR_MARKER: dict[str, str] = {
    "record_id": "record_id",
    "collection_day": "dx_tm_days",
    "marker": "tm_type",
    "value": "tm_num_result",
    "unit": "tm_result_units",
}

PANEL_TEST: dict[str, str] = {
    "record_id": "record_id",
    "cancer_seq": "ca_seq",
    "report_day": "dx_cpt_rep_days",
    "specimen_day": "dx_path_proc_cpt_days",  # biopsy or surgery that gave the sample
    "sample_id": "cpt_genie_sample_id",
    "sample_type": "sample_type",
    "assay": "cpt_seq_assay_id",
}

# Genomic files. These come from GENIE's genomic pipeline, not from BPC
# curation, so they use cBioPortal names, not BPC ones. Joined to PANEL_TEST
# by sample id. Not in the BPC data guide: names are from the cBioPortal file
# format documentation, all VERIFY.

# One row per mutation call (MAF). The file may begin with "#" comment lines.
MUTATION: dict[str, str] = {
    "sample_id": "Tumor_Sample_Barcode",
    "gene": "Hugo_Symbol",
    "variant_class": "Variant_Classification",
    "protein_change": "HGVSp_Short",
}

# Wide: one row per gene, then one column per sample id holding its copy
# number call. Every column other than the gene column is a sample.
CNA: dict[str, str] = {
    "gene": "Hugo_Symbol",
}

# One row per fusion call per gene: a fusion of two genes may appear twice.
FUSION: dict[str, str] = {
    "sample_id": "Tumor_Sample_Barcode",
    "gene": "Hugo_Symbol",
    "fusion": "Fusion",
}

# Panel coverage: one row per genomic region a panel covers. A region
# without a gene symbol is intergenic. includeInPanel is "TRUE"/"FALSE".
PANEL_COVERAGE: dict[str, str] = {
    "panel_id": "SEQ_ASSAY_ID",
    "gene": "Hugo_Symbol",
    "included": "includeInPanel",
}
