"""Line-of-therapy rule. Pure: no I/O, input events are not modified.

Any logic change here bumps LINE_RULE_VERSION and needs a new dataset load.

1. Group treatment_start events by their regimen attribute into regimens, each with a start day (earliest start), end day (latest treatment_end for that regimen, or None if any drug has no end), and its drug_ids.
2. A regimen starting before advanced_disease_day (or when that is None) is adjuvant. All adjuvant regimens merge into one line 0.
3. The first regimen on or after advanced_disease_day starts line 1.
4. A later regimen starts a new line only if a progressing assessment falls strictly after the current line’s start and on or before this regimen’s start. Otherwise it merges into the current line: drugs unioned, end extended, regimen id appended.
"""

from dataclasses import dataclass

from kaplora.timeline import Event

LINE_RULE_VERSION = "lot-v1"


@dataclass
class Line:
    line_no: int
    setting: str  # "adjuvant" (line 0) or "metastatic" (line 1+)
    start_day: int
    end_day: int | None  # None = at least one drug has no recorded end
    drug_ids: list[str]  # in order of first start
    regimen_ids: list[str]  # in order of start


@dataclass
class _Regimen:
    regimen_id: str
    start_day: int
    end_day: int | None
    drug_ids: list[str]


def _build_regimens(events: list[Event]) -> list[_Regimen]:
    """Group treatment events by regimen, ordered by regimen start day."""
    starts = sorted(
        (e for e in events if e.event_type == "treatment_start"),
        key=lambda e: e.day,  # stable: input order breaks ties
    )
    # Latest treatment_end per (regimen, drug).
    ends: dict[tuple[str, str], int] = {}
    for e in events:
        if e.event_type == "treatment_end":
            key = (e.attributes.get("regimen"), e.attributes.get("drug_id"))
            ends[key] = max(ends.get(key, e.day), e.day)

    regimens: dict[str, _Regimen] = {}
    for e in starts:
        regimen_id = e.attributes.get("regimen")
        drug_id = e.attributes.get("drug_id")
        if regimen_id is None or drug_id is None:
            raise ValueError("treatment_start event is missing regimen or drug_id")
        reg = regimens.setdefault(regimen_id, _Regimen(regimen_id, e.day, None, []))
        if drug_id not in reg.drug_ids:
            reg.drug_ids.append(drug_id)

    for reg in regimens.values():
        drug_ends = [ends.get((reg.regimen_id, d)) for d in reg.drug_ids]
        reg.end_day = None if None in drug_ends else max(drug_ends)

    # Already in start order: dicts keep insertion order and starts were sorted.
    return list(regimens.values())


def _new_line(line_no: int, setting: str, reg: _Regimen) -> Line:
    return Line(line_no, setting, reg.start_day, reg.end_day, list(reg.drug_ids), [reg.regimen_id])


def _merge(line: Line, reg: _Regimen) -> None:
    """Fold a regimen into a line. An open-ended (None) end dominates."""
    for d in reg.drug_ids:
        if d not in line.drug_ids:
            line.drug_ids.append(d)
    line.regimen_ids.append(reg.regimen_id)
    if line.end_day is None or reg.end_day is None:
        line.end_day = None
    else:
        line.end_day = max(line.end_day, reg.end_day)


def assign_lines(events: list[Event], advanced_disease_day: int | None) -> list[Line]:
    progression_days = [
        e.day
        for e in events
        if e.event_type == "assessment" and e.attributes.get("progressing") is True
    ]

    lines: list[Line] = []
    adjuvant: Line | None = None
    current: Line | None = None  # current metastatic line

    for reg in _build_regimens(events):
        if advanced_disease_day is None or reg.start_day < advanced_disease_day:
            if adjuvant is None:
                adjuvant = _new_line(0, "adjuvant", reg)
                lines.append(adjuvant)
            else:
                _merge(adjuvant, reg)
        elif current is None:
            current = _new_line(1, "metastatic", reg)
            lines.append(current)
        elif any(current.start_day < d <= reg.start_day for d in progression_days):
            current = _new_line(current.line_no + 1, "metastatic", reg)
            lines.append(current)
        else:
            _merge(current, reg)

    return lines
