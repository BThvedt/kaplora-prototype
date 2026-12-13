"""Write synthetic patients as GENIE-shaped CSV files.

Stand-in input for the ETL while the real GENIE BPC files are unavailable.
The output is made up and must never be read as evidence: record ids start
with SYN- and the ETL loads it under datasets.source = 'synthetic_genie'.

A row is a dict of source column name -> cell text; a blank cell is "".
Seven of the nine clinical files are written (pathology and non-index
diagnoses have no columns the ETL reads); the four genomic files are
written by synthetic_genomic.py.

    cd pipeline && uv run python -m kaplora.genie.synthetic
"""

import argparse
import csv
import logging
from collections.abc import Callable, Iterable
from pathlib import Path

from kaplora.genie import columns as c
from kaplora.genie import synthetic_genomic as genomic
from kaplora.genie import values as v
from kaplora.genie.synthetic_cases import CASES
from kaplora.genie.synthetic_truth import Assessment, TruthPatient

log = logging.getLogger(__name__)

DEFAULT_OUT_DIR = Path(__file__).resolve().parents[3] / "data" / "synthetic_genie"

Row = dict[str, str]


def _cell(value: int | str | None) -> str:
    return "" if value is None else str(value)


def _earliest(days: Iterable[int | None]) -> int | None:
    """The earliest known day; None if every day is missing."""
    return min((day for day in days if day is not None), default=None)


def _expand(patterns: dict[str, str], name: str, slots: Iterable[object]) -> list[str]:
    """Column names for a repeated group, slot by slot: all of slot 1, then slot 2..."""
    return [p.format(**{name: slot}) for slot in slots for p in patterns.values()]


_HEADERS: dict[str, list[str]] = {
    "patient": list(c.PATIENT.values()),
    "diagnosis": list(c.DIAGNOSIS.values()) + _expand(c.DIAGNOSIS_PER_SITE, "site", c.MET_SITES),
    "regimen": list(c.REGIMEN.values()) + _expand(c.REGIMEN_PER_DRUG, "slot", c.DRUG_SLOTS),
    "imaging": list(c.IMAGING.values()),
    "med_onc": list(c.MED_ONC.values()),
    "tumor_marker": list(c.TUMOR_MARKER.values()),
    "panel_test": list(c.PANEL_TEST.values()),
}


def _blank(file_key: str) -> Row:
    return dict.fromkeys(_HEADERS[file_key], "")


def _first_seq(p: TruthPatient) -> int:
    """ca_seq of the first index cancer: 0 if it is the only one, else 1."""
    return 0 if p.index_cancer_count == 1 else 1


def _patient_rows(p: TruthPatient) -> list[Row]:
    def from_birth(day: int | None) -> int | None:
        # Blank if the day is unknown or diagnosis cannot be placed on the birth scale.
        return None if day is None or p.dx_day_from_birth is None else p.dx_day_from_birth + day

    row = _blank("patient")
    row[c.PATIENT["record_id"]] = p.record_id
    row[c.PATIENT["institution"]] = "SYN"
    row[c.PATIENT["birth_year"]] = "1970"  # a fixed made-up year
    row[c.PATIENT["sex"]] = v.SEX_FEMALE
    row[c.PATIENT["index_cancer_count"]] = _cell(p.index_cancer_count)
    row[c.PATIENT["death_day_from_birth"]] = _cell(from_birth(p.death_day))
    row[c.PATIENT["last_alive_day_from_birth"]] = _cell(from_birth(p.last_alive_day))
    return [row]


def _diagnosis_rows(p: TruthPatient) -> list[Row]:
    d = c.DIAGNOSIS
    stage_iv = p.stage == v.STAGE_IV
    row = _blank("diagnosis")
    row[d["record_id"]] = p.record_id
    row[d["diagnosis_day_from_birth"]] = _cell(p.dx_day_from_birth)
    if p.dx_day_from_birth is not None:
        row[d["age_dx"]] = _cell(p.dx_day_from_birth // 365)  # whole years
    row[d["stage"]] = p.stage
    row[d["histology"]] = v.HISTOLOGY_DUCTAL
    row[d["er"]], row[d["pr"]] = p.er, p.pr
    row[d["her2_ihc"]], row[d["her2_ish"]] = p.her2_ihc, p.her2_ish
    row[d["her2_summary"]] = p.her2_summary
    if stage_iv:  # ca_dmets_yn is filled for stage IV only
        at_dx = any(m.day == 0 for m in p.mets)
        row[d["distant_mets_at_dx"]] = v.DMETS_AT_DX_YES if at_dx else v.DMETS_AT_DX_NO
    elif p.mets:  # dx_to_dmets_days is filled for stage I-III only
        row[d["first_distant_met_day"]] = _cell(_earliest(m.day for m in p.mets))
    for site in c.MET_SITES:
        row[c.DIAGNOSIS_PER_SITE["site_flag"].format(site=site)] = v.MET_ABSENT
    for met in p.mets:
        row[c.DIAGNOSIS_PER_SITE["site_flag"].format(site=met.site)] = v.MET_PRESENT
        row[c.DIAGNOSIS_PER_SITE["site_day"].format(site=met.site)] = _cell(met.day)
    # A second index cancer is a copy of the first: enough to trigger the skip.
    first = _first_seq(p)
    return [{**row, d["cancer_seq"]: _cell(first + i)} for i in range(p.index_cancer_count)]


def _regimen_rows(p: TruthPatient) -> list[Row]:
    out = []
    for regimen in p.regimens:
        if len(regimen.drugs) > len(c.DRUG_SLOTS):
            raise ValueError(f"{p.record_id}: regimen {regimen.number} has too many drugs")
        ends = [drug.end_day for drug in regimen.drugs]
        ongoing = None in ends
        row = _blank("regimen")
        row[c.REGIMEN["record_id"]] = p.record_id
        row[c.REGIMEN["cancer_seq"]] = _cell(_first_seq(p))
        row[c.REGIMEN["regimen_number"]] = _cell(regimen.number)
        row[c.REGIMEN["discontinued"]] = v.DISCONTINUED_NO if ongoing else v.DISCONTINUED_YES
        row[c.REGIMEN["regimen_start_day"]] = _cell(_earliest(drug.start_day for drug in regimen.drugs))
        row[c.REGIMEN["regimen_end_day"]] = "" if ongoing else _cell(max(ends))
        for slot, drug in zip(c.DRUG_SLOTS, regimen.drugs):
            cells = {
                "drug_name": drug.name,
                "drug_start_day": drug.start_day,
                "drug_end_day": drug.end_day,
                "drug_end_or_last_given_day": drug.end_day,
            }
            for key, value in cells.items():
                row[c.REGIMEN_PER_DRUG[key].format(slot=slot)] = _cell(value)
        out.append(row)
    return out


def _assessment_rows(
    file_key: str, cols: dict[str, str], day_key: str, record_id: str, items: tuple[Assessment, ...]
) -> list[Row]:
    return [
        {**_blank(file_key), cols["record_id"]: record_id, cols[day_key]: _cell(a.day), cols["status"]: a.status}
        for a in items
    ]


def _tumor_marker_rows(p: TruthPatient) -> list[Row]:
    t = c.TUMOR_MARKER
    return [
        {**_blank("tumor_marker"), t["record_id"]: p.record_id, t["collection_day"]: _cell(m.day),
         t["marker"]: m.marker, t["value"]: _cell(m.value), t["unit"]: m.unit}
        for m in p.markers
    ]


def _panel_test_rows(p: TruthPatient) -> list[Row]:
    """One row per sample that has a panel-test record."""
    t = c.PANEL_TEST
    return [{
        **_blank("panel_test"), t["record_id"]: p.record_id, t["cancer_seq"]: _cell(_first_seq(p)),
        t["report_day"]: _cell(s.report_day), t["specimen_day"]: _cell(s.specimen_day),
        t["sample_id"]: p.sample_id(i), t["sample_type"]: s.sample_type, t["assay"]: genomic.SYNTHETIC_PANEL,
    } for i, s in enumerate(p.samples) if s.in_panel_file]


_BUILDERS: dict[str, Callable[[TruthPatient], list[Row]]] = {
    "patient": _patient_rows,
    "diagnosis": _diagnosis_rows,
    "regimen": _regimen_rows,
    "imaging": lambda p: _assessment_rows("imaging", c.IMAGING, "scan_day", p.record_id, p.scans),
    "med_onc": lambda p: _assessment_rows("med_onc", c.MED_ONC, "visit_day", p.record_id, p.visits),
    "tumor_marker": _tumor_marker_rows,
    "panel_test": _panel_test_rows,
    "mutations": genomic.mutation_rows,
    "fusions": genomic.fusion_rows,
}


def header(file_key: str) -> list[str]:
    """Source column names of one written file, in order (for CNA, the fixed
    columns only, before the sample columns)."""
    if file_key in genomic.HEADERS:
        return list(genomic.HEADERS[file_key])
    if file_key not in _HEADERS:
        raise ValueError(f"no synthetic rows are written for file {file_key!r}")
    return list(_HEADERS[file_key])


def rows(file_key: str, patient: TruthPatient) -> list[Row]:
    """The rows one patient contributes to one file. Not for CNA, which is
    one column per sample across patients (see synthetic_genomic.cna_table)."""
    header(file_key)  # raises for a file that is not written
    if file_key not in _BUILDERS:
        raise ValueError(f"file {file_key!r} is not written row by row per patient")
    return _BUILDERS[file_key](patient)


def write_files(patients: Iterable[TruthPatient], out_dir: Path) -> None:
    """Write every file (clinical CSVs, then genomic TSVs) into out_dir,
    creating it if needed."""
    patients = list(patients)
    out_dir.mkdir(parents=True, exist_ok=True)
    for file_key in _HEADERS:
        with (out_dir / c.FILES[file_key]).open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=header(file_key))
            writer.writeheader()
            for patient in patients:
                writer.writerows(rows(file_key, patient))
    genomic.write_files(patients, out_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Write synthetic GENIE-shaped CSV files.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    write_files(CASES, args.out)
    log.info("wrote %d synthetic patients to %s", len(CASES), args.out)


if __name__ == "__main__":
    main()
