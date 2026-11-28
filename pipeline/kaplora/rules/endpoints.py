"""Real-world PFS rule. Pure: no I/O, input events are not modified.

Any logic change here bumps ENDPOINT_RULE_VERSION and needs a new dataset load.

For a line starting on day S, under one of four definitions:

1. Progression days are assessment events with progressing: true, split by source. pfs_i uses imaging only; pfs_m uses med_onc only; pfs_i_or_m uses either; pfs_i_and_m uses the later of the first imaging and first med_onc progression after S, and has no progression event if either source is missing.
2. The event day is the first qualifying progression strictly after S, or the death day, whichever is earlier.
3. If an event day exists and is on or before the censor day (or there is no censor day): days = event - S, event = true.
4. Otherwise, if the censor day is after S: days = censor - S, event = false.
5. If the censor day is on or before S: days = None, event = None (undefined; counted in QA).
6. The next line's start does not truncate the interval. A switch without progression is not an event.
7. An unknown definition name raises.
8. If there is no event day and no censor day: days = None, event = None (undefined; counted in QA).
9. A death day on or before S raises: a line cannot start on or after the day of death.
"""

from dataclasses import dataclass

from kaplora.timeline import Event

ENDPOINT_RULE_VERSION = "rwpfs-v1"

# Definition name -> assessment sources it reads.
_SOURCES: dict[str, tuple[str, ...]] = {
    "pfs_i": ("imaging",),
    "pfs_m": ("med_onc",),
    "pfs_i_or_m": ("imaging", "med_onc"),
    "pfs_i_and_m": ("imaging", "med_onc"),
}


@dataclass(frozen=True)
class Outcome:
    days: int | None  # None = undefined
    event: bool | None  # True = progression or death, False = censored


def _first_progression(events: list[Event], line_start: int, sources: tuple[str, ...]) -> int | None:
    """Earliest progressing assessment from these sources strictly after line start."""
    days = [
        e.day
        for e in events
        if e.event_type == "assessment"
        and e.attributes.get("progressing") is True
        and e.attributes.get("source") in sources
        and e.day > line_start
    ]
    return min(days, default=None)


def _progression_day(events: list[Event], line_start: int, definition: str) -> int | None:
    sources = _SOURCES[definition]
    if definition != "pfs_i_and_m":
        return _first_progression(events, line_start, sources)
    # Both sources must have progressed; the later of the two firsts is the day.
    firsts = [_first_progression(events, line_start, (s,)) for s in sources]
    return None if None in firsts else max(firsts)


def rw_pfs(
    line_start: int,
    events: list[Event],
    death_day: int | None,
    censor_day: int | None,
    definition: str,
) -> Outcome:
    if definition not in _SOURCES:
        raise ValueError(f"unknown rwPFS definition {definition!r}")
    if death_day is not None and death_day <= line_start:
        raise ValueError("death day is on or before line start")

    # A missing progression day never suppresses death as the event.
    candidates = [d for d in (_progression_day(events, line_start, definition), death_day) if d is not None]
    event_day = min(candidates, default=None)

    if event_day is not None and (censor_day is None or event_day <= censor_day):
        return Outcome(event_day - line_start, True)
    if censor_day is not None and censor_day > line_start:
        return Outcome(censor_day - line_start, False)
    return Outcome(None, None)
