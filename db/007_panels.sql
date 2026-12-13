-- Sequencing panels in a load: which genes each panel covers. Lets a reader
-- of genomic events and decision_points.genomic_known tell "not found" (gene
-- on the panel, no alteration) from "not tested" (gene not on the panel).
-- Cited by panel_id = the `panel` attribute of genomic events.
--
-- Keyed by dataset, not by patient: a panel belongs to a release, not to a
-- person, so this is the one timeline table without record_id. Rows go with
-- their load (ON DELETE CASCADE), like every other cohort table.
CREATE TABLE panels (
  dataset_id  int  NOT NULL REFERENCES datasets(dataset_id) ON DELETE CASCADE,
  panel_id    text NOT NULL,                    -- source assay id (GENIE SEQ_ASSAY_ID)
  genes       text[] NOT NULL,                  -- derived: genes with any region included in the panel, sorted
  PRIMARY KEY (dataset_id, panel_id)
);

CREATE INDEX panels_genes_idx ON panels USING gin (genes);
