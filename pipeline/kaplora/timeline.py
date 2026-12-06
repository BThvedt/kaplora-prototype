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


@dataclass(frozen=True)
class DecisionContext:
    """What a disease module is told about a patient at a decision point.
    Only therapy before the decision is included."""

    as_of_day: int
    subtype: dict[str, str]
    advanced_disease_day: int | None
    prior_lines: tuple[PriorLine, ...]
    sex: str | None  # raw source wording
    age_dx_days: int | None  # exact age at diagnosis, in days
