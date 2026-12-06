"""Tumor-marker trend before a decision day. Pure: no I/O.

Any logic change here bumps MARKER_SLOPE_RULE_VERSION and needs a new
dataset load. Mirrored in docs/rules/marker-slope.md.

1. Only lab events for the disease's markers are read, with a day from
   as_of_day - 90 to as_of_day, both included. Nothing after as_of_day is
   ever read.
2. Results with a zero or negative value are dropped (no logarithm; usually
   "below detection", not a measurement).
3. Markers are never mixed. A marker qualifies with at least 2 results whose
   first and last days are at least 14 days apart: closer results would be
   extrapolated to a monthly rate from assay noise.
4. Among qualifying markers the one with the most results is used; ties go
   to the earlier marker in the disease's list.
5. The slope is the least-squares slope of ln(value) against day, times 30:
   a relative change per 30 days, comparable across markers and units
   (0.10 is roughly +10% a month; a doubling in 30 days is 0.693).
6. No qualifying marker: no slope, with a reason. span_too_short if some
   marker had 2 or more results; one_result if the best had one;
   no_results otherwise.
"""

from math import log

from kaplora.timeline import Event

MARKER_SLOPE_RULE_VERSION = "tm-slope-v1"

WINDOW_DAYS = 90
PER_DAYS = 30
MIN_RESULTS = 2
MIN_SPAN_DAYS = 14  # VERIFY

NO_RESULTS, ONE_RESULT, SPAN_TOO_SHORT = "no_results", "one_result", "span_too_short"
REASONS = (NO_RESULTS, ONE_RESULT, SPAN_TOO_SHORT)


def _fit(points: list[tuple[int, float]]) -> float:
    """Least-squares slope of ln(value) per PER_DAYS days."""
    mean_day = sum(day for day, _ in points) / len(points)
    mean_log = sum(log(value) for _, value in points) / len(points)
    above = sum((day - mean_day) * (log(value) - mean_log) for day, value in points)
    below = sum((day - mean_day) ** 2 for day, _ in points)
    return above / below * PER_DAYS


def marker_slope_or_reason(
    events: list[Event], as_of_day: int, markers: tuple[str, ...]
) -> tuple[float | None, str | None]:
    """(slope, None), or (None, reason) when there is no slope."""
    by_marker: dict[str, list[tuple[int, float]]] = {}
    for e in events:
        if e.event_type != "lab" or e.attributes.get("marker") not in markers:
            continue
        value = e.attributes.get("value")
        if as_of_day - WINDOW_DAYS <= e.day <= as_of_day and value is not None and value > 0:
            by_marker.setdefault(e.attributes["marker"], []).append((e.day, value))

    def span(points: list[tuple[int, float]]) -> int:
        return max(day for day, _ in points) - min(day for day, _ in points)

    qualifying = [
        (marker, by_marker[marker]) for marker in markers  # in order of preference
        if marker in by_marker
        and len(by_marker[marker]) >= MIN_RESULTS and span(by_marker[marker]) >= MIN_SPAN_DAYS
    ]
    if qualifying:
        _, points = max(qualifying, key=lambda item: len(item[1]))  # first maximum wins ties
        return _fit(points), None
    most = max((len(points) for points in by_marker.values()), default=0)
    if most >= MIN_RESULTS:
        return None, SPAN_TOO_SHORT
    return None, ONE_RESULT if most == 1 else NO_RESULTS


def marker_slope(events: list[Event], as_of_day: int, markers: tuple[str, ...]) -> float | None:
    return marker_slope_or_reason(events, as_of_day, markers)[0]
