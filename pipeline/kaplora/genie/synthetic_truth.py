"""Truth records for synthetic GENIE-shaped patients.

A TruthPatient is what "really happened" to a made-up patient, written
before any file exists. The generator turns it into GENIE-shaped rows; the
ETL reads those rows; the result is compared with this record.

Deliberately not built on kaplora.timeline.Event: the ETL emits Events, so
a truth made of Events would be checking the ETL against its own output
format. Days are from diagnosis. Text fields hold GENIE's source wording.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Drug:
    name: str  # as GENIE writes it, e.g. "Letrozole(CGS 20267,Femara)"
    start_day: int | None  # None = start day missing in the source
    end_day: int | None  # None = still on it at last follow-up


@dataclass(frozen=True)
class Regimen:
    number: int  # GENIE regimen_number, 1-based in start order
    drugs: tuple[Drug, ...]


@dataclass(frozen=True)
class Assessment:
    day: int
    status: str  # values.STATUS_*


@dataclass(frozen=True)
class Met:
    site: str  # a columns.MET_SITES word
    day: int | None  # 0 = present at diagnosis; None = site recorded, day missing


@dataclass(frozen=True)
class Marker:
    day: int
    marker: str  # values.MARKER_*
    value: float
    unit: str


@dataclass(frozen=True)
class TruthPatient:
    record_id: str
    why: str  # the one thing this case is here to exercise

    # Diagnosis. dx_day_from_birth None models a missing diagnosis day.
    dx_day_from_birth: int | None
    stage: str
    er: str
    pr: str
    her2_ihc: str
    her2_ish: str
    her2_summary: str

    # Follow-up, in days from diagnosis.
    last_alive_day: int
    death_day: int | None = None

    mets: tuple[Met, ...] = ()
    regimens: tuple[Regimen, ...] = ()
    scans: tuple[Assessment, ...] = ()  # imaging reports
    visits: tuple[Assessment, ...] = ()  # medical oncologist notes
    markers: tuple[Marker, ...] = ()  # tumor-marker blood results
    sequencing_day: int | None = 100  # day the panel-test report came back; None = no report
    index_cancer_count: int = 1

    # What the ETL should conclude. None = not asserted for this case.
    expect_skip: str | None = None  # reason the patient is not loaded
    expect_hr: str | None = None  # positive / negative / unknown
    expect_her2: str | None = None  # positive / low / zero / unknown
    expect_metastatic_lines: int | None = None
