"""Read the GENIE files and group their rows by patient.

Seven clinical CSV files are read: patient, index diagnosis, regimen,
imaging, med-onc, tumor marker, panel test. Three genomic files are read:
mutations, copy number (CNA), fusions; and the panel coverage file. Every
file is required: without the genomic files an empty alterations list would
claim "nothing found", and without coverage "not found" could not be told
from "not tested".

Each file must carry every column named for it in columns.py; other columns
are kept in the row but never looked at. Cells are passed on as read.

The genomic and coverage files are tab-separated; the genomic files carry
sample ids, not record ids.
- Lines starting with "#" (MAF version headers) are skipped.
- The CNA file is wide (gene rows, sample columns) and is turned into one
  (gene, cell) pair per sample, in file order.
- A sample's calls go to the patient whose panel-test row names that sample.
  A sample no panel-test row names cannot be placed: it is left out and
  reported as a genomic_sample_without_panel_test issue, one per file it
  appears in, with the file key as detail (a sample id would identify).
"""

import csv
from collections.abc import Iterator
from pathlib import Path
from typing import TextIO

from kaplora.genie import columns as c
from kaplora.genie.panels import panel_genes
from kaplora.genie.records import Issue, PatientRows, Row, SampleCalls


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
    "mutations": list(c.MUTATION.values()),
    "cna": list(c.CNA.values()),  # plus one column per sample
    "fusions": list(c.FUSION.values()),
    "panel_coverage": list(c.PANEL_COVERAGE.values()),
}
_TAB_SEPARATED = ("mutations", "cna", "fusions", "panel_coverage")
# Every clinical file has a record_id column under the same logical name.
_RECORD_ID = c.PATIENT["record_id"]


def _uncommented(handle: TextIO) -> Iterator[str]:
    return (line for line in handle if not line.startswith("#"))


def _read_with_header(data_dir: Path, file_key: str) -> tuple[list[str], list[Row]]:
    path = data_dir / c.FILES[file_key]
    if not path.is_file():
        raise FileNotFoundError(f"GENIE file not found: {path}")
    with path.open(encoding="utf-8", newline="") as handle:
        if file_key in _TAB_SEPARATED:
            reader = csv.DictReader(_uncommented(handle), delimiter="\t")
        else:
            reader = csv.DictReader(handle)
        header = list(reader.fieldnames or [])
        missing = [col for col in REQUIRED_COLUMNS[file_key] if col not in header]
        if missing:
            raise ValueError(f"{path.name} is missing columns: {', '.join(missing)}")
        return header, [{key: value or "" for key, value in row.items()} for row in reader]


def _read(data_dir: Path, file_key: str) -> list[Row]:
    return _read_with_header(data_dir, file_key)[1]


def read_genomic_calls(data_dir: Path) -> dict[str, SampleCalls]:
    """Every sample's calls from the three genomic files, keyed by sample id."""
    calls: dict[str, SampleCalls] = {}

    def of(sample_id: str) -> SampleCalls:
        return calls.setdefault(sample_id.strip(), SampleCalls())

    for row in _read(data_dir, "mutations"):
        of(row[c.MUTATION["sample_id"]]).mutations.append(row)
    header, rows = _read_with_header(data_dir, "cna")
    samples = [col for col in header if col != c.CNA["gene"]]
    for row in rows:
        for sample_id in samples:
            of(sample_id).copy_number.append((row[c.CNA["gene"]], row[sample_id]))
    for row in _read(data_dir, "fusions"):
        of(row[c.FUSION["sample_id"]]).fusions.append(row)
    return calls


def _files_naming(calls: SampleCalls) -> list[str]:
    parts = (("mutations", calls.mutations), ("cna", calls.copy_number), ("fusions", calls.fusions))
    return [file_key for file_key, found in parts if found]


def read_cohort(data_dir: Path) -> tuple[list[PatientRows], list[Issue]]:
    """One PatientRows per row of the patient file, in that file's order, and
    load-level issues (genomic samples that could not be placed)."""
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

    owner = {
        row[c.PANEL_TEST["sample_id"]].strip(): patient
        for patient in patients.values() for row in patient.panel_tests
    }
    issues = []
    for sample_id, calls in read_genomic_calls(data_dir).items():
        if sample_id in owner:
            owner[sample_id].genomic[sample_id] = calls
        else:
            issues += [Issue("genomic_sample_without_panel_test", f) for f in _files_naming(calls)]
    return list(patients.values()), issues


def read_panel_genes(data_dir: Path) -> dict[str, frozenset[str]]:
    """Covered genes per panel id, from the panel coverage file."""
    return panel_genes(_read(data_dir, "panel_coverage"))


def read_patient_rows(data_dir: Path) -> list[PatientRows]:
    """The patients of read_cohort, without the load-level issues."""
    return read_cohort(data_dir)[0]
