"""Read the GENIE CSV files and group their rows by patient.

Seven files are read: patient, index diagnosis, regimen, imaging, med-onc,
tumor marker, panel test.
Each must carry every column named for it in columns.py; other columns are
kept in the row but never looked at. Cells are stripped of nothing: rows
are passed on as read.
"""

import csv
from pathlib import Path

from kaplora.genie import columns as c
from kaplora.genie.records import PatientRows, Row


def _expand(patterns: dict[str, str], name: str, slots) -> list[str]:
    return [p.format(**{name: slot}) for slot in slots for p in patterns.values()]


REQUIRED_COLUMNS: dict[str, list[str]] = {
    "patient": list(c.PATIENT.values()),
    "diagnosis": list(c.DIAGNOSIS.values()) + _expand(c.DIAGNOSIS_PER_SITE, "site", c.MET_SITES),
    "regimen": list(c.REGIMEN.values()) + _expand(c.REGIMEN_PER_DRUG, "slot", c.DRUG_SLOTS),
    "imaging": list(c.IMAGING.values()),
    "med_onc": list(c.MED_ONC.values()),
    "tumor_marker": list(c.TUMOR_MARKER.values()),
    "panel_test": list(c.PANEL_TEST.values()),
}
# Every one of these files has a record_id column under the same logical name.
_RECORD_ID = c.PATIENT["record_id"]


def _read(data_dir: Path, file_key: str) -> list[Row]:
    path = data_dir / c.FILES[file_key]
    if not path.is_file():
        raise FileNotFoundError(f"GENIE file not found: {path}")
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [col for col in REQUIRED_COLUMNS[file_key] if col not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path.name} is missing columns: {', '.join(missing)}")
        return [{key: value or "" for key, value in row.items()} for row in reader]


def read_patient_rows(data_dir: Path) -> list[PatientRows]:
    """One PatientRows per row of the patient file, in that file's order."""
    patients = {
        row[_RECORD_ID]: PatientRows(row, [], [], [], []) for row in _read(data_dir, "patient")
    }
    for file_key, attribute in (
        ("diagnosis", "diagnoses"), ("regimen", "regimens"), ("imaging", "scans"),
        ("med_onc", "visits"), ("tumor_marker", "markers"), ("panel_test", "panel_tests"),
    ):
        for row in _read(data_dir, file_key):
            if row[_RECORD_ID] not in patients:
                # No record id in the message: it must never reach a log.
                raise ValueError(f"{c.FILES[file_key]} has a row for a patient not in the patient file")
            getattr(patients[row[_RECORD_ID]], attribute).append(row)
    return list(patients.values())
