CREATE TABLE patients (
  dataset_id            int  NOT NULL REFERENCES datasets(dataset_id) ON DELETE CASCADE,
  record_id             text NOT NULL,
  disease               text NOT NULL,          -- 'breast', 'nsclc', ...
  institution           text,
  birth_year            int,
  sex                   text,
  age_dx                numeric,
  stage_dx              text,
  histology             text,
  subtype               jsonb NOT NULL DEFAULT '{}',   -- derived by disease module
  de_novo_metastatic    boolean,
  advanced_disease_day  int,
  sequencing_day        int,
  death_day             int,
  censor_day            int,
  PRIMARY KEY (dataset_id, record_id)
);

CREATE INDEX patients_subtype_idx ON patients USING gin (subtype);