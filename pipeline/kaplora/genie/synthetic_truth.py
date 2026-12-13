"""Truth records for synthetic GENIE-shaped patients.

A TruthPatient is what "really happened" to a made-up patient, written
before any file exists. The generator turns it into GENIE-shaped rows; the
ETL reads those rows; the result is compared with this record.

Deliberately not built on kaplora.timeline.Event: the ETL emits Events, so
a truth made of Events would be checking the ETL against its own output
format. Days are from diagnosis. Text fields hold GENIE's source wording.
"""

from dataclasses import dataclass

from kaplora.genie import values as v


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
class Mutation:
    gene: str
    variant_class: str  # MAF Variant_Classification, e.g. "Missense_Mutation"
    protein_change: str  # HGVSp_Short, e.g. "p.H1047R"


@dataclass(frozen=True)
class Fusion:
    gene: str  # one partner; a two-gene fusion is written once per partner
    fusion: str  # e.g. "ESR1-CCDC170 fusion"


@dataclass(frozen=True)
class Sample:
    """One sequenced specimen. Its id is <record_id>-S<position, from 1>."""

    report_day: int | None = 100  # None = report day blank in the source
    specimen_day: int | None = None
    sample_type: str = v.SAMPLE_PRIMARY
    mutations: tuple[Mutation, ...] = ()
    copy_number: tuple[tuple[str, str], ...] = ()  # (gene, raw call such as "2")
    fusions: tuple[Fusion, ...] = ()
    in_panel_file: bool = True  # False: calls written but no panel-test row (cannot be placed)
    why: str = ""  # for samples that exercise something
    # What the ETL should list, written by hand as "GENE kind", in event order.
    expect_alterations: tuple[str, ...] = ()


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
    samples: tuple[Sample, ...] = (Sample(),)  # sequenced specimens; () = no panel test
    index_cancer_count: int = 1

    # What the ETL should conclude. None = not asserted for this case.
    expect_skip: str | None = None  # reason the patient is not loaded
    expect_hr: str | None = None  # positive / negative / unknown
    expect_her2: str | None = None  # positive / low / zero / unknown
    expect_metastatic_lines: int | None = None

    @property
    def sequencing_day(self) -> int | None:
        """The earliest report day among samples with a panel-test row."""
        days = [s.report_day for s in self.samples if s.in_panel_file and s.report_day is not None]
        return min(days, default=None)

    def sample_id(self, position: int) -> str:
        """Id of the sample at this 0-based position in samples."""
        return f"{self.record_id}-S{position + 1}"
