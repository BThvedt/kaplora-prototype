-- The timeline. One row per thing that happened on a day. Type-specific
-- detail lives in attributes; docs/events.md lists the required keys per type.
CREATE TABLE events (
  event_id    bigserial PRIMARY KEY,
  dataset_id  int  NOT NULL,
  record_id   text NOT NULL,
  event_type  text NOT NULL CHECK (event_type IN (
                'diagnosis','metastasis','local_therapy',
                'treatment_start','treatment_end',
                'assessment','biomarker','genomic','lab','death')),
  day         int  NOT NULL,                    -- days from index diagnosis; may be negative
  attributes  jsonb NOT NULL DEFAULT '{}',
  provenance  text,                             -- registry | curated | derived
  FOREIGN KEY (dataset_id, record_id)
    REFERENCES patients(dataset_id, record_id) ON DELETE CASCADE
);

CREATE INDEX events_timeline_idx ON events (dataset_id, record_id, day);
CREATE INDEX events_type_idx     ON events (dataset_id, event_type);
CREATE INDEX events_attributes_idx ON events USING gin (attributes);