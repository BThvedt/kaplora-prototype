-- One row per (patient, metastatic line start): the state known before the
-- line and the outcome of it. This is what the cohort matcher trains on and
-- the shape the index patient is rendered into. Built by the ETL from
-- patients, events and lines; plain table in Phase 1, materialized later.
CREATE TABLE decision_points (
  dataset_id                 int  NOT NULL,
  record_id                  text NOT NULL,
  line_no                    int  NOT NULL CHECK (line_no >= 1),  -- metastatic lines only
  as_of_day                  int  NOT NULL,     -- = lines.start_day
  days_since_advanced        int,
  prior_drug_ids             text[] NOT NULL DEFAULT '{}',
  prior_class_ids            text[] NOT NULL DEFAULT '{}',
  progressed_on_classes      text[] NOT NULL DEFAULT '{}',  -- classes with a progression event on that line
  exposures_by_class         jsonb NOT NULL DEFAULT '{}',   -- {class_id: {settings: [adjuvant|metastatic], last_line_no, progressed_on}}
  prior_line_pfs_days        int,               -- pfs_i_or_m of line_no - 1
  subtype                    jsonb NOT NULL DEFAULT '{}',   -- receptor keys from patients.subtype plus menopausal status as of this point; hard-filter keys
  disease_features           jsonb NOT NULL DEFAULT '{}',   -- derived at this point (e.g. endocrine_resistance)
  biomarkers_known           jsonb NOT NULL DEFAULT '{}',   -- {marker: {value, sample_day, specimen}} with sample_day <= as_of_day
  genomic_known              jsonb NOT NULL DEFAULT '[]',   -- derived: [{sample_id, report_day, specimen_day?, specimen, panel, alterations}], report_day <= as_of_day; [] = nothing reported yet
  met_sites                  text[] NOT NULL DEFAULT '{}',
  visceral                   boolean,           -- any met_site in the disease module's VISCERAL_SITES
  tm_slope_90d               numeric,           -- tumor-marker slope over the 90 days before as_of_day
  treated_with_drug_ids      text[] NOT NULL,   -- = lines.drug_ids for this line
  outcome_pfs_i_or_m_days    int,               -- primary outcome; other variants stay on lines
  outcome_pfs_i_or_m_event   boolean,
  PRIMARY KEY (dataset_id, record_id, line_no),
  -- An undefined outcome is NULL in both columns.
  CHECK ((outcome_pfs_i_or_m_days IS NULL) = (outcome_pfs_i_or_m_event IS NULL)),
  FOREIGN KEY (dataset_id, record_id, line_no)
    REFERENCES lines(dataset_id, record_id, line_no) ON DELETE CASCADE
);

CREATE INDEX decision_points_line_no_idx       ON decision_points (dataset_id, line_no);
CREATE INDEX decision_points_subtype_idx       ON decision_points USING gin (subtype);
CREATE INDEX decision_points_features_idx      ON decision_points USING gin (disease_features);
CREATE INDEX decision_points_prior_classes_idx ON decision_points USING gin (prior_class_ids);
CREATE INDEX decision_points_progressed_idx    ON decision_points USING gin (progressed_on_classes);
CREATE INDEX decision_points_treated_with_idx  ON decision_points USING gin (treated_with_drug_ids);