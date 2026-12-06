from dataclasses import dataclass, field

@dataclass(frozen=True)
class Event:
    event_type: str
    day: int
    attributes: dict = field(default_factory=dict)

@dataclass(frozen=True)
class DrugCourse:
    """One drug within a prior line, as plain values for a disease module."""

    drug_id: str
    class_ids: tuple[str, ...]  # drug and payload classes, from the ontology
    start_day: int
    end_day: int | None  # None = no end recorded
    progressed_on_day: int | None  # day the patient progressed on this drug, if she did


@dataclass(frozen=True)
class PriorLine:
    """A line of therapy that came before a decision point."""

    line_no: int
    setting: str  # "adjuvant" (line 0) or "metastatic"
    start_day: int
    courses: tuple[DrugCourse, ...]
