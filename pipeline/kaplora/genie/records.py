"""Small records shared by the GENIE transform modules."""

from dataclasses import dataclass, field

Row = dict[str, str]  # source column name -> cell text; "" is a blank cell


@dataclass(frozen=True)
class SampleCalls:
    """Everything the genomic files hold for one sample id, in file order."""

    mutations: list[Row] = field(default_factory=list)  # MAF rows
    copy_number: list[tuple[str, str]] = field(default_factory=list)  # (gene, raw cell)
    fusions: list[Row] = field(default_factory=list)


@dataclass(frozen=True)
class PatientRows:
    """Everything the GENIE files hold for one record_id."""

    patient: Row
    diagnoses: list[Row]  # index cancers only
    regimens: list[Row]
    scans: list[Row]  # imaging reports
    visits: list[Row]  # medical oncologist notes
    markers: list[Row] = field(default_factory=list)  # tumor-marker results
    panel_tests: list[Row] = field(default_factory=list)  # sequencing reports
    # Genomic calls by sample id, for this patient's samples that have any.
    # A sequenced sample with no calls is simply absent here.
    genomic: dict[str, SampleCalls] = field(default_factory=dict)


@dataclass(frozen=True)
class Issue:
    """Something the load's QA report counts. Never patient-identifying."""

    kind: str  # undocumented_value, unresolved_drug, regimen_after_death, ...
    detail: str


def day_cell(row: Row, column: str) -> int | None:
    """A day count from a cell: None if blank, ValueError if not a whole number."""
    text = row[column].strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        raise ValueError(f"{column}: {text!r} is not a day count") from None
    if number != int(number):
        raise ValueError(f"{column}: {text!r} is not a whole number of days")
    return int(number)
