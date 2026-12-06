"""Tests for kaplora.rules.stop_reason: why a line of therapy ended.

GENIE records that a regimen was discontinued, not why, so the reason is
inferred from what happened around the end day. Toxicity, completion and
other reasons cannot be told apart and are left as None (not recorded).
"""

import pytest

from kaplora.rules.stop_reason import STOP_WINDOW_DAYS, stop_reason

START, END = 100, 400


def reason(
    progression_days: list[int] = (),
    death_day: int | None = None,
    next_line_start_day: int | None = None,
    end_day: int | None = END,
) -> str | None:
    return stop_reason(START, end_day, list(progression_days), death_day, next_line_start_day)


def test_window_is_the_progressed_on_window():
    from kaplora.decision_points import PROGRESSED_ON_WINDOW_DAYS

    assert STOP_WINDOW_DAYS == PROGRESSED_ON_WINDOW_DAYS == 30  # VERIFY


# --- ongoing -----------------------------------------------------------------


def test_no_end_day_is_ongoing():
    assert reason(end_day=None) == "ongoing"


def test_ongoing_even_with_a_progression_on_record():
    # Treatment beyond progression happens; without an end day it has not stopped.
    assert reason([300], end_day=None) == "ongoing"


def test_no_end_day_but_the_patient_died_is_death():
    # GENIE leaves the end blank for a drug still being given at death; calling
    # that line ongoing would be wrong.
    assert reason(death_day=260, end_day=None) == "death"
    assert reason([200], death_day=260, end_day=None) == "death"


def test_no_end_day_but_a_later_line_started_is_not_recorded():
    # The end is missing, not absent: the line cannot be called ongoing, and a
    # death long after the next line is not why this one stopped.
    assert reason(end_day=None, next_line_start_day=450) is None
    assert reason(death_day=900, end_day=None, next_line_start_day=450) is None


# --- progression -------------------------------------------------------------


@pytest.mark.parametrize("day,expected", [
    (369, None),  # 31 days before the end: too early to be the reason
    (370, "progression"),  # 30 days before
    (400, "progression"),  # the end day itself
    (430, "progression"),  # scan 30 days after stopping, no next line
    (431, None),
])
def test_progression_around_the_end_with_no_next_line(day, expected):
    assert reason([day]) == expected


@pytest.mark.parametrize("day,expected", [
    (500, "progression"),  # the scan came 100 days after stopping, still before the next line
    (520, "progression"),  # on the day the next line starts
    (521, None),  # after the next line started: that progression belongs to the next line
])
def test_progression_up_to_the_next_line_start(day, expected):
    assert reason([day], next_line_start_day=520) == expected


def test_next_line_sooner_than_the_window_closes_it():
    # Next line starts 10 days after the end; a progression at day 425 is on the next line.
    assert reason([425], next_line_start_day=410) is None


def test_progression_before_the_line_started_never_counts():
    # A 20-day line: the progression 5 days before it started is why it began, not why it ended.
    assert stop_reason(100, 120, [95], None, None) is None
    assert stop_reason(100, 120, [100], None, None) == "progression"


# --- death -------------------------------------------------------------------


@pytest.mark.parametrize("death_day,expected", [
    (400, "death"),  # died on treatment
    (430, "death"),  # within 30 days of the last dose
    (431, None),
])
def test_death_soon_after_the_end(death_day, expected):
    assert reason(death_day=death_day) == expected


def test_death_takes_priority_over_progression():
    # Progressed, then died within the window: death is the harder fact.
    assert reason([390], death_day=410) == "death"


def test_late_death_leaves_progression():
    assert reason([390], death_day=900) == "progression"


def test_death_recorded_before_the_end_day_is_still_death():
    # A source error (dose dated after death); the line ended because the patient died.
    assert reason(death_day=380) == "death"


# --- not recorded ------------------------------------------------------------


def test_ended_with_nothing_around_it_is_not_recorded():
    # Could be toxicity, completion or choice: the data cannot say.
    assert reason() is None
    assert reason(next_line_start_day=450) is None  # a switch without progression


def test_end_before_start_is_malformed():
    with pytest.raises(ValueError):
        stop_reason(400, 100, [], None, None)


# --- synthetic patients, through lines_build ---------------------------------


@pytest.mark.parametrize("record_id,expected", [
    # Adjuvant anastrozole ended at the relapse (day 700: the advanced-disease
    # day counts as a progression); lines 1 and 2 each ended within 30 days
    # of a progressing scan (1090, 1380).
    ("SYN-G01", ["progression", "progression", "progression"]),
    ("SYN-G15", [None]),  # one line that ended at day 800 with only stable scans
    ("SYN-G16", ["death"]),  # no end day, died at day 260
    ("SYN-G02", ["ongoing"]),
    # Adjuvant goserelin + exemestane ended on the day of relapse.
    ("SYN-G19", ["progression", "ongoing"]),
    # Five years of adjuvant letrozole finished at day 1900; the relapse at
    # day 2600 is not why it stopped.
    ("SYN-G21", [None, "ongoing"]),
    ("SYN-G12", [None]),  # regimen dated after death: a source error, no reason given
])
def test_stop_reason_per_line(record_id, expected, rows_for, drug_index):
    from kaplora.genie.transform import transform_patient
    from kaplora.lines_build import build_lines

    got = transform_patient(rows_for(record_id), drug_index)
    built = build_lines(got.events, got.advanced_disease_day, got.death_day, got.censor_day)
    assert [b.stop_reason for b in built] == expected
