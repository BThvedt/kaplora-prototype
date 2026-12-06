"""Why a line of therapy ended. Pure: no I/O.

Any logic change here bumps STOP_REASON_RULE_VERSION and needs a new dataset
load. Mirrored in docs/rules/stop-reason.md.

The source says that a regimen was discontinued, not why, so the reason is
inferred from what happened around the end day. Toxicity, completion and
other reasons cannot be told apart: they are None (not recorded).

Inputs: the line's start and end day, the days of progression, the death
day and the next line's start day, as plain values.

1. No end day:
   a. a later line started: None (the end is simply missing);
   b. the patient died: death (the source leaves the end blank for a drug
      still being given at death);
   c. otherwise: ongoing.
2. Death on or before end day + 30: death. This wins over progression.
3. A progression from max(start day, end day - 30) up to the next line's
   start day, or to end day + 30 when there is no next line (both ends
   included): progression. A next line starting sooner than 30 days after
   the end closes the window at its start.
4. Otherwise: None.
5. An end day before the start day raises ValueError.
"""

STOP_REASON_RULE_VERSION = "stop-v1"

# Same length as decision_points.PROGRESSED_ON_WINDOW_DAYS, so "stopped for
# progression" and "progressed on" agree. Placeholder; VERIFY with the advisor.
STOP_WINDOW_DAYS = 30

ONGOING, DEATH, PROGRESSION = "ongoing", "death", "progression"
REASONS = (PROGRESSION, DEATH, ONGOING)


def stop_reason(
    start_day: int,
    end_day: int | None,
    progression_days: list[int],
    death_day: int | None,
    next_line_start_day: int | None,
) -> str | None:
    if end_day is None:
        if next_line_start_day is not None:
            return None
        return ONGOING if death_day is None else DEATH
    if end_day < start_day:
        raise ValueError("line ends before it starts")
    if death_day is not None and death_day <= end_day + STOP_WINDOW_DAYS:
        return DEATH
    first = max(start_day, end_day - STOP_WINDOW_DAYS)
    last = end_day + STOP_WINDOW_DAYS if next_line_start_day is None else next_line_start_day
    if any(first <= day <= last for day in progression_days):
        return PROGRESSION
    return None
