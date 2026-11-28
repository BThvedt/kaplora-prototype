from dataclasses import dataclass, field

@dataclass(frozen=True)
class Event:
    event_type: str
    day: int
    attributes: dict = field(default_factory=dict)