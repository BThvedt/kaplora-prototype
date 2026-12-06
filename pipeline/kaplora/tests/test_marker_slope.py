"""Tests for kaplora.rules.marker_slope: the tumor-marker trend before a
decision day.

The slope is the change in the natural log of the marker per 30 days, so
0.10 is roughly +10% a month and a doubling in 30 days is ln 2 = 0.693.
"""

from math import e, log

import pytest

from kaplora.rules.marker_slope import (
    MIN_RESULTS,
    MIN_SPAN_DAYS,
    PER_DAYS,
    WINDOW_DAYS,
    marker_slope,
    marker_slope_or_reason,
)
from kaplora.timeline import Event

BREAST = ("CA15-3", "CA2729", "CEA")  # the disease's markers, in order of preference


def lab(day: int, value: float, marker: str = "CA15-3") -> Event:
    return Event("lab", day, {"marker": marker, "value": value, "unit": "U/mL"})


def slope(events: list[Event], as_of_day: int = 90) -> float | None:
    return marker_slope(events, as_of_day, BREAST)


def test_constants():
    assert (WINDOW_DAYS, PER_DAYS, MIN_RESULTS) == (90, 30, 2)
    assert MIN_SPAN_DAYS == 14  # VERIFY


def test_doubling_in_thirty_days():
    assert slope([lab(60, 100), lab(90, 200)]) == pytest.approx(log(2))


def test_halving_is_negative():
    assert slope([lab(60, 200), lab(90, 100)]) == pytest.approx(-log(2))


def test_flat_is_zero():
    assert slope([lab(30, 50), lab(60, 50), lab(90, 50)]) == pytest.approx(0.0)


def test_slope_is_relative_so_the_unit_does_not_matter():
    # 30 -> 60 and 3000 -> 6000 are the same trend.
    assert slope([lab(60, 30), lab(90, 60)]) == pytest.approx(slope([lab(60, 3000), lab(90, 6000)]))


def test_steady_doubling_over_three_results():
    assert slope([lab(30, 100), lab(60, 200), lab(90, 400)]) == pytest.approx(log(2))


def test_least_squares_line_through_results_that_do_not_line_up():
    # ln values 0, 1, 1 at 0, 30 and 60 days: the fitted slope is 0.5 per 30 days.
    assert slope([lab(0, 1), lab(30, e), lab(60, e)], as_of_day=60) == pytest.approx(0.5)


# --- which results are read --------------------------------------------------


def test_window_includes_ninety_days_back_and_the_decision_day():
    assert slope([lab(0, 100), lab(90, 200)]) == pytest.approx(log(2) / 3)


def test_result_older_than_the_window_is_ignored():
    # Day -1 is 91 days before the decision: only one result is left.
    assert slope([lab(-1, 100), lab(90, 200)]) is None


def test_result_after_the_decision_day_is_never_read():
    # A rise after the treatment started must not describe the patient at the decision.
    assert slope([lab(60, 100), lab(90, 100), lab(91, 900)]) == pytest.approx(0.0)


def test_one_result_is_not_a_trend():
    assert slope([lab(90, 100)]) is None


def test_two_results_on_the_same_day_are_not_a_trend():
    assert slope([lab(90, 100), lab(90, 120)]) is None


def test_no_results():
    assert slope([]) is None
    assert slope([Event("assessment", 80, {"source": "imaging", "progressing": True})]) is None


def test_zero_or_negative_values_are_dropped():
    # No logarithm exists; a zero is usually "below detection", not a measurement.
    assert slope([lab(30, 0), lab(60, 100), lab(90, 200)]) == pytest.approx(log(2))
    assert slope([lab(60, 0), lab(90, 200)]) is None


# --- results too close together ----------------------------------------------


def test_results_closer_than_fourteen_days_are_not_extrapolated():
    # 100 -> 110 in 5 days would read as +57% a month; that is assay noise.
    assert slope([lab(85, 100), lab(90, 110)]) is None
    assert slope([lab(77, 100), lab(90, 110)]) is None  # 13 days apart


def test_fourteen_days_apart_is_enough():
    assert slope([lab(76, 100), lab(90, 200)]) == pytest.approx(log(2) / 14 * 30)


def test_span_is_first_to_last_so_a_cluster_with_an_early_result_counts():
    assert slope([lab(60, 100), lab(88, 100), lab(90, 100)]) == pytest.approx(0.0)


def test_a_short_span_marker_does_not_block_another_marker():
    events = [lab(85, 100, "CA15-3"), lab(88, 100, "CA15-3"), lab(90, 100, "CA15-3"),
              lab(60, 10, "CEA"), lab(90, 20, "CEA")]
    assert slope(events) == pytest.approx(log(2))  # CEA: fewer results, but a real span


# --- why there is no slope ---------------------------------------------------


@pytest.mark.parametrize("events,reason", [
    ([], "no_results"),
    ([lab(91, 100)], "no_results"),  # after the decision day
    ([lab(60, 0), lab(90, 0)], "no_results"),  # nothing usable
    ([lab(90, 100)], "one_result"),
    ([lab(60, 100, "CA15-3"), lab(90, 5, "CEA")], "one_result"),  # one each: never mixed
    ([lab(85, 100), lab(90, 110)], "span_too_short"),
    ([lab(90, 100), lab(90, 120)], "span_too_short"),  # same day
])
def test_reason_for_a_missing_slope(events, reason):
    assert marker_slope_or_reason(events, 90, BREAST) == (None, reason)


def test_no_reason_when_there_is_a_slope():
    value, reason = marker_slope_or_reason([lab(60, 100), lab(90, 200)], 90, BREAST)
    assert (value, reason) == (pytest.approx(log(2)), None)


# --- which marker is used ----------------------------------------------------


def test_the_marker_with_more_results_is_used():
    events = [lab(60, 100, "CA15-3"), lab(90, 100, "CA15-3"),
              lab(30, 10, "CEA"), lab(60, 20, "CEA"), lab(90, 40, "CEA")]
    assert slope(events) == pytest.approx(log(2))  # CEA: three results


def test_a_tie_goes_to_the_preferred_marker():
    events = [lab(60, 100, "CEA"), lab(90, 200, "CEA"),
              lab(60, 50, "CA15-3"), lab(90, 50, "CA15-3")]
    assert slope(events) == pytest.approx(0.0)  # CA15-3 comes first


def test_markers_are_never_mixed_in_one_fit():
    # One CA15-3 result and one CEA result are not two points on a line.
    assert slope([lab(60, 100, "CA15-3"), lab(90, 5, "CEA")]) is None


def test_a_marker_the_disease_does_not_use_is_ignored():
    assert slope([lab(60, 1, "PSA"), lab(90, 2, "PSA")]) is None


def test_synthetic_patient_rising_ca15_3(rows_for, drug_index):
    # SYN-G01, first metastatic line at day 720: CA15-3 30 -> 42 -> 60 over
    # days 660-720 (doubling in 60 days); CEA flat with two results.
    from kaplora.genie.transform import transform_patient

    events = transform_patient(rows_for("SYN-G01"), drug_index).events
    assert marker_slope(events, 720, BREAST) == pytest.approx(log(2) / 2, abs=1e-3)
    assert marker_slope(events, 1110, BREAST) == pytest.approx(log(2) / 2)
