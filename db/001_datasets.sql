-- Every load of a cohort release gets one row here. Everything downstream
-- cites dataset_id so an estimate can say exactly which load it came from.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE datasets (
  dataset_id            serial PRIMARY KEY,
  source                text NOT NULL,          -- 'genie_bpc'
  release               text NOT NULL,          -- 'brca_v1.0_public'
  loaded_at             timestamptz NOT NULL DEFAULT now(),
  line_rule_version     text NOT NULL,          -- e.g. 'lot-v1'
  endpoint_rule_version text NOT NULL,          -- e.g. 'rwpfs-v1'
  ontology_version      text,
  qa_report             jsonb,
  notes                 text,
  UNIQUE (source, release, line_rule_version, endpoint_rule_version)
);