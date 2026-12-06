-- One row per line of therapy per patient. Written by the ETL from
-- rules/lines.py (lot-v1) and rules/endpoints.py (rwpfs-v1); never edited by
-- hand. Cited by decision_points and by every estimate.
CREATE TABLE lines (
  dataset_id        int  NOT NULL,
  record_id         text NOT NULL,
  line_no           int  NOT NULL CHECK (line_no >= 0),  -- 0 = adjuvant/neoadjuvant; 1.. = metastatic
  setting           text NOT NULL CHECK (setting IN ('adjuvant','metastatic')),
  start_day         int  NOT NULL,
  end_day           int,                        -- NULL = at least one drug has no recorded end
  drug_ids          text[] NOT NULL,            -- ontology drug ids, order of first appearance
  class_ids         text[] NOT NULL DEFAULT '{}',   -- derived: classes via ontology edges
  regimen_ids       text[] NOT NULL DEFAULT '{}',   -- source regimen ids merged into this line
  stop_reason       text CHECK (stop_reason IS NULL OR stop_reason IN
                      ('progression','death','toxicity','other','completed','ongoing')),  -- NULL = not recorded
  -- rwPFS under the four PRISSMM definitions (docs/rules/endpoints.md)
  pfs_i_days        int,  pfs_i_event        boolean,
  pfs_m_days        int,  pfs_m_event        boolean,
  pfs_i_or_m_days   int,  pfs_i_or_m_event   boolean,
  pfs_i_and_m_days  int,  pfs_i_and_m_event  boolean,
  outcomes          jsonb NOT NULL DEFAULT '{}',   -- disease-specific endpoints (MRD, DoR, ...)
  next_line_start_day int,                      -- start_day of the next metastatic line, if any
  PRIMARY KEY (dataset_id, record_id, line_no),
  CHECK ((line_no = 0) = (setting = 'adjuvant')),
  -- An undefined outcome is NULL in both columns of its pair.
  CHECK ((pfs_i_days IS NULL)       = (pfs_i_event IS NULL)),
  CHECK ((pfs_m_days IS NULL)       = (pfs_m_event IS NULL)),
  CHECK ((pfs_i_or_m_days IS NULL)  = (pfs_i_or_m_event IS NULL)),
  CHECK ((pfs_i_and_m_days IS NULL) = (pfs_i_and_m_event IS NULL)),
  FOREIGN KEY (dataset_id, record_id)
    REFERENCES patients(dataset_id, record_id) ON DELETE CASCADE
);

CREATE INDEX lines_line_no_idx ON lines (dataset_id, line_no);
CREATE INDEX lines_drugs_idx   ON lines USING gin (drug_ids);
CREATE INDEX lines_classes_idx ON lines USING gin (class_ids);