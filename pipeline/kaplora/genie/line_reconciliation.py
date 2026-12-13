"""Our lines of therapy against the source's curated regimen order. Pure:
no I/O. Method and results: docs/line-rule-validation.md.

A QA check, not a rule: it changes nothing that is stored, so it has no
version constant.

1. Regimens are rebuilt from the events on their own, not taken from the
   line rule: start = earliest treatment_start; end = latest treatment_end,
   or None (still running) if any of its drug starts has no end.
2. Each regimen in a line is placed:
   - adjuvant: in line 0;
   - line_start: the first regimen of a metastatic line;
   - merged_after_break: a later regimen of a metastatic line starting
     BREAK_DAYS (8 weeks) or more after the latest end of the regimens
     before it in that line (the source would call it a new regimen);
   - merged_switch: any other later regimen (overlapping, or a shorter
     gap, or an earlier regimen still running).
3. Structural issues, which lot-v1 should never produce:
   regimen_in_no_line, regimen_in_several_lines (detail: regimen id), and
   lines_not_in_regimen_order (lines' regimens, read in line order, are
   not in start order).
4. Source check: regimen_number_not_in_start_order (detail: the regimen
   whose number is below the one started before it). Only checked when
   every regimen id is a whole number.
"""

from dataclasses import dataclass

from kaplora.genie.records import Issue
from kaplora.rules.lines import Line
from kaplora.timeline import Event

BREAK_DAYS = 56  # the source's own boundary: a break of 8+ weeks ends a regimen

ADJUVANT, LINE_START = "adjuvant", "line_start"
MERGED_SWITCH, MERGED_AFTER_BREAK = "merged_switch", "merged_after_break"
PLACEMENTS = (ADJUVANT, LINE_START, MERGED_SWITCH, MERGED_AFTER_BREAK)


@dataclass(frozen=True)
class Placement:
    regimen_id: str
    line_no: int
    placement: str  # one of PLACEMENTS


def regimen_days(events: list[Event]) -> dict[str, tuple[int, int | None]]:
    """regimen id -> (start day, end day or None), in start order."""
    starts: dict[str, list[tuple[str, int]]] = {}
    ends: dict[tuple[str, str], int] = {}
    for e in events:
        regimen, drug = e.attributes.get("regimen"), e.attributes.get("drug_id")
        if e.event_type == "treatment_start":
            starts.setdefault(regimen, []).append((drug, e.day))
        elif e.event_type == "treatment_end":
            ends[(regimen, drug)] = max(ends.get((regimen, drug), e.day), e.day)
    out = {}
    for regimen, drugs in starts.items():
        drug_ends = [ends.get((regimen, drug)) for drug, _ in drugs]
        end = None if None in drug_ends else max(drug_ends)
        out[regimen] = (min(day for _, day in drugs), end)
    return dict(sorted(out.items(), key=lambda item: item[1][0]))


def _number_order_issues(regimens: dict[str, tuple[int, int | None]]) -> list[Issue]:
    ids = list(regimens)
    if not all(i.strip().isdigit() for i in ids):
        return []
    return [Issue("regimen_number_not_in_start_order", later)
            for earlier, later in zip(ids, ids[1:]) if int(later) < int(earlier)]


def reconcile(events: list[Event], lines: list[Line]) -> tuple[list[Placement], list[Issue]]:
    """Each regimen's placement in our lines, and any issues."""
    regimens = regimen_days(events)
    issues = _number_order_issues(regimens)
    placements, seen = [], set()
    for line in lines:
        latest_end: int | None = -10**9  # nothing before the first regimen
        for position, regimen_id in enumerate(line.regimen_ids):
            if regimen_id in seen:
                issues.append(Issue("regimen_in_several_lines", regimen_id))
                continue
            seen.add(regimen_id)
            start, end = regimens.get(regimen_id, (line.start_day, None))
            if line.line_no == 0:
                placement = ADJUVANT
            elif position == 0:
                placement = LINE_START
            elif latest_end is not None and start - latest_end >= BREAK_DAYS:
                placement = MERGED_AFTER_BREAK
            else:
                placement = MERGED_SWITCH
            placements.append(Placement(regimen_id, line.line_no, placement))
            latest_end = None if latest_end is None or end is None else max(latest_end, end)
    issues += [Issue("regimen_in_no_line", r) for r in regimens if r not in seen]
    in_line_order = [r for line in lines for r in line.regimen_ids if r in regimens]
    starts = [regimens[r][0] for r in dict.fromkeys(in_line_order)]
    if starts != sorted(starts):
        issues.append(Issue("lines_not_in_regimen_order", ""))
    return placements, issues
