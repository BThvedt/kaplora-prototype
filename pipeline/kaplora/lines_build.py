"""Events -> lines of therapy with their rwPFS outcomes. Pure: no I/O.

Plumbing only: the logic is in rules/lines.py and rules/endpoints.py. Not
tied to any source, so the cohort ETL and the decision-point builder for an
index patient both use it.

1. Lines come from assign_lines, unchanged.
2. Each metastatic line (line_no >= 1) gets rw_pfs under all four
   definitions. The adjuvant line (line 0) gets none.
3. A line starting on or after the death day is a source error that rw_pfs
   refuses. The line is kept, its four outcomes are undefined, and
   after_death is set so the caller can count it.
4. next_line_start_day is the start of the next line in order, so the
   adjuvant line points at line 1. None for the last line.
"""

from dataclasses import dataclass

from kaplora.rules.endpoints import Outcome, rw_pfs
from kaplora.rules.lines import Line, assign_lines
from kaplora.timeline import Event

# The four PRISSMM definitions, in the column order of the lines table.
DEFINITIONS: tuple[str, ...] = ("pfs_i", "pfs_m", "pfs_i_or_m", "pfs_i_and_m")

_UNDEFINED = Outcome(None, None)


@dataclass(frozen=True)
class BuiltLine:
    line: Line
    outcomes: dict[str, Outcome]  # definition -> outcome; empty for line 0
    next_line_start_day: int | None
    after_death: bool  # starts on or after the death day (source error)


def build_lines(
    events: list[Event],
    advanced_disease_day: int | None,
    death_day: int | None,
    censor_day: int | None,
) -> list[BuiltLine]:
    lines = assign_lines(events, advanced_disease_day)
    built = []
    for position, line in enumerate(lines):
        following = lines[position + 1].start_day if position + 1 < len(lines) else None
        after_death = death_day is not None and line.start_day >= death_day
        if line.line_no == 0:
            outcomes: dict[str, Outcome] = {}
        elif after_death:
            outcomes = dict.fromkeys(DEFINITIONS, _UNDEFINED)
        else:
            outcomes = {
                name: rw_pfs(line.start_day, events, death_day, censor_day, name)
                for name in DEFINITIONS
            }
        built.append(BuiltLine(line, outcomes, following, after_death))
    return built
