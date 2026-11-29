-- Every load of a cohort release gets one row here. Everything downstream
-- cites dataset_id so an estimate can say exactly which load it came from.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE datasets (
  dataset_id            serial PRIMARY KEY,
  source                text NOT NULL,          -- 'genie_bpc'
  release               text NOT NULL,          -- 'brca_v1.0_public'
  loaded_at             timestamptz NOT NULL DEFAULT now(),
  rule_versions         jsonb NOT NULL,         -- every rule version used, e.g.
                                                -- {"lines": "lot-v1", "endpoints": "rwpfs-v1",
                                                --  "subtype": "breast-subtype-v1",
                                                --  "advanced_disease": "adv-v1"}
  ontology_version      text,                   -- FK to ontology_versions, added in 006
  qa_report             jsonb,
  notes                 text,
  UNIQUE (source, release, rule_versions)
);