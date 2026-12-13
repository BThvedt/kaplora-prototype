"""Tests for kaplora.genie.line_reconciliation: our lines against the
source's curated regimen order (docs/line-rule-validation.md).

Most tests run the real line rule on hand-written events, so they show how
lot-v1 relates to regimens. The structural checks use hand-built lines,
because the rule never produces those faults.
"""

import pytest

from kaplora.genie.line_reconciliation import BREAK_DAYS, Placement, reconcile
from kaplora.rules.lines import Line, assign_lines
from kaplora.timeline import Event


def regimen(number: str, start: int, end: int | None, drug_id: str = "letrozole") -> list[Event]:
    attributes = {"drug_id": drug_id, "regimen": number}
    events = [Event("treatment_start", start, dict(attributes))]
    if end is not None:
        events.append(Event("treatment_end", end, dict(attributes)))
    return events


def progression(day: int) -> Event:
    return Event("assessment", day, {"source": "imaging", "progressing": True})


def placements(events: list[Event], advanced_day: int | None = 0) -> list[tuple[str, int, str]]:
    found, issues = reconcile(events, assign_lines(events, advanced_day))
    assert issues == []
    return [(p.regimen_id, p.line_no, p.placement) for p in found]


def test_break_is_eight_weeks():
    assert BREAK_DAYS == 56  # the source's rule: a break of 8+ weeks ends a regimen


def test_one_regimen_per_line_when_each_follows_a_progression():
    events = [*regimen("1", 10, 300), progression(290), *regimen("2", 310, None)]
    assert placements(events) == [("1", 1, "line_start"), ("2", 2, "line_start")]


def test_regimens_before_advanced_disease_are_adjuvant():
    # Line 0 holds every adjuvant regimen; "line 1" is then regimen 3.
    events = [*regimen("1", 30, 700, "tamoxifen"), *regimen("2", 710, 1800, "anastrozole"),
              *regimen("3", 2000, None, "fulvestrant")]
    assert placements(events, advanced_day=1990) == [
        ("1", 0, "adjuvant"), ("2", 0, "adjuvant"), ("3", 1, "line_start"),
    ]


def test_swap_without_progression_is_a_merged_switch():
    # Palbociclib swapped for abemaciclib with no progression: one line to an oncologist.
    events = [*regimen("1", 20, 200, "palbociclib"), *regimen("2", 210, None, "abemaciclib")]
    assert placements(events) == [("1", 1, "line_start"), ("2", 1, "merged_switch")]


def test_regimen_starting_while_the_line_still_runs_is_a_switch():
    # A drug added on top: the earlier regimen has no end yet.
    events = [*regimen("1", 20, None, "letrozole"), *regimen("2", 100, None, "palbociclib")]
    assert placements(events) == [("1", 1, "line_start"), ("2", 1, "merged_switch")]


@pytest.mark.parametrize("gap, placement", [
    (55, "merged_switch"),
    (56, "merged_after_break"),  # 8 weeks: the source starts a new regimen, we keep the line
])
def test_break_edge(gap, placement):
    events = [*regimen("1", 20, 200), *regimen("2", 200 + gap, None)]
    assert placements(events)[1] == ("2", 1, placement)


def test_break_is_measured_from_the_latest_end_in_the_line():
    # Regimen 2 ran until day 400, so regimen 3 on day 420 follows it closely,
    # even though regimen 1 ended long before.
    events = [*regimen("1", 20, 100), *regimen("2", 120, 400), *regimen("3", 420, None)]
    assert [p for _, _, p in placements(events)] == ["line_start", "merged_switch", "merged_switch"]


def test_regimen_number_out_of_start_order_is_a_source_issue():
    # Regimen 2 started before regimen 1: the curated order is not by start.
    events = [*regimen("2", 10, 100), *regimen("1", 120, None)]
    _, issues = reconcile(events, assign_lines(events, 0))
    assert [(i.kind, i.detail) for i in issues] == [("regimen_number_not_in_start_order", "1")]


def test_non_numeric_regimen_ids_are_not_order_checked():
    events = [*regimen("b", 10, 100), *regimen("a", 120, None)]
    assert reconcile(events, assign_lines(events, 0))[1] == []


# --- structural issues: hand-built lines ------------------------------------


def line(line_no: int, start: int, *regimen_ids: str) -> Line:
    return Line(line_no, "metastatic", start, None, ["letrozole"], list(regimen_ids))


EVENTS = [*regimen("1", 10, 100), *regimen("2", 300, None)]


def test_regimen_in_no_line_is_an_issue():
    found, issues = reconcile(EVENTS, [line(1, 10, "1")])
    assert [(i.kind, i.detail) for i in issues] == [("regimen_in_no_line", "2")]
    assert [p.regimen_id for p in found] == ["1"]


def test_regimen_in_several_lines_is_an_issue():
    _, issues = reconcile(EVENTS, [line(1, 10, "1", "2"), line(2, 300, "2")])
    assert [(i.kind, i.detail) for i in issues] == [("regimen_in_several_lines", "2")]


def test_lines_out_of_regimen_start_order_is_an_issue():
    _, issues = reconcile(EVENTS, [line(1, 300, "2"), line(2, 10, "1")])
    assert [i.kind for i in issues] == ["lines_not_in_regimen_order"]


def test_placement_is_a_plain_record():
    assert Placement("1", 1, "line_start") == Placement("1", 1, "line_start")
