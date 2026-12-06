INSERT INTO datasets (source, release, rule_versions)
VALUES ('synthetic', 'dev',
        '{"lines": "lot-v1", "endpoints": "rwpfs-v1", "subtype": "breast-subtype-v2", "advanced_disease": "adv-v1"}');

INSERT INTO patients (dataset_id, record_id, disease, sex, age_dx, stage_dx,
                      subtype, de_novo_metastatic, advanced_disease_day)
VALUES (1, 'SYN-001', 'breast', 'Female', 52, 'Stage II',
        '{"hr": "positive", "her2": "low"}', false, 400);

INSERT INTO events (dataset_id, record_id, event_type, day, attributes, provenance) VALUES
 (1, 'SYN-001', 'diagnosis',       0,   '{"stage": "Stage II", "histology": "IDC"}', 'registry'),
 (1, 'SYN-001', 'biomarker',       0,   '{"marker": "ER",   "value": "positive", "specimen": "primary"}', 'registry'),
 (1, 'SYN-001', 'biomarker',       0,   '{"marker": "PR",   "value": "negative", "specimen": "primary"}', 'registry'),
 (1, 'SYN-001', 'biomarker',       0,   '{"marker": "HER2", "ihc": "1+", "ish": null, "specimen": "primary"}', 'registry'),
 (1, 'SYN-001', 'treatment_start', 30,  '{"drug_id": "anastrozole", "regimen": "adj1", "setting": "adjuvant"}', 'curated'),
 (1, 'SYN-001', 'treatment_end',   380, '{"drug_id": "anastrozole", "regimen": "adj1"}', 'curated'),
 (1, 'SYN-001', 'metastasis',      400, '{"site": "bone", "status": "new"}', 'curated'),
 (1, 'SYN-001', 'treatment_start', 410, '{"drug_id": "letrozole",   "regimen": "r1"}', 'curated'),
 (1, 'SYN-001', 'treatment_start', 410, '{"drug_id": "palbociclib", "regimen": "r1"}', 'curated'),
 (1, 'SYN-001', 'assessment',      500, '{"source": "imaging", "criteria": "RECIST", "status": "stable", "progressing": false}', 'curated'),
 (1, 'SYN-001', 'assessment',      600, '{"source": "imaging", "criteria": "RECIST", "status": "progressing", "progressing": true}', 'curated'),
 (1, 'SYN-001', 'treatment_end',   605, '{"drug_id": "letrozole",   "regimen": "r1"}', 'curated'),
 (1, 'SYN-001', 'treatment_end',   605, '{"drug_id": "palbociclib", "regimen": "r1"}', 'curated');