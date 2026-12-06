-- Ontology: drugs, concepts and the edges between them. Tables hold the
-- CURRENT version only; ontology_versions records each load and consumers
-- (datasets, audits) record the version they used. Old versions are
-- reproducible from the committed source files, not from these tables.
CREATE TABLE drugs (
  drug_id        text PRIMARY KEY,              -- stable slug, e.g. 'trastuzumab_deruxtecan'
  preferred_name text NOT NULL,
  rxnorm_cui     text,
  ncit_code      text,
  synonyms       text[] NOT NULL DEFAULT '{}',  -- brand names, salts, source spellings
  route          text,
  notes          text
);

CREATE TABLE concepts (
  concept_id   text PRIMARY KEY,                -- e.g. 'pathway:pi3k_akt_mtor', 'payload:deruxtecan'
  concept_type text NOT NULL CHECK (concept_type IN
                 ('target','pathway','payload','payload_class','drug_class','regimen','modality')),
  name         text NOT NULL,
  notes        text
);

CREATE TABLE edges (
  from_id  text NOT NULL,                       -- drug_id or concept_id
  to_id    text NOT NULL REFERENCES concepts(concept_id),  -- so a load truncates all three tables in one statement
  relation text NOT NULL CHECK (relation IN
             ('targets','in_pathway','has_payload','member_of_class','component_of','has_modality')),
  PRIMARY KEY (from_id, to_id, relation)
);
CREATE INDEX edges_to_idx ON edges (to_id);

CREATE TABLE ontology_versions (
  version          text PRIMARY KEY,            -- e.g. 'onto-3f9a2c1b0d4e'
  loaded_at        timestamptz NOT NULL DEFAULT now(),
  content_hash     text NOT NULL,               -- hash of the source CSVs / export
  is_current       boolean NOT NULL DEFAULT false,
  notes            text
);
CREATE UNIQUE INDEX ontology_versions_current_idx
  ON ontology_versions (is_current) WHERE is_current;

-- datasets is created in 001, before this table exists, so its foreign key
-- is added here.
ALTER TABLE datasets
  ADD CONSTRAINT datasets_ontology_version_fkey
  FOREIGN KEY (ontology_version) REFERENCES ontology_versions(version);