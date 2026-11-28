import pytest
from kaplora.timeline import Event
from kaplora.rules.endpoints import rw_pfs, Outcome, ENDPOINT_RULE_VERSION


def ev(t, day, **attrs):
    return Event(t, day, attrs)


def prog(day, source):
    return ev("assessment", day, source=source, progressing=True)


def test_version():
    assert ENDPOINT_RULE_VERSION == "rwpfs-v1"


def test_imaging_progression_is_event():
    events = [prog(600, "imaging")]
    assert rw_pfs(410, events, None, 900, "pfs_i") == Outcome(190, True)


def test_progression_before_line_start_is_ignored():
    events = [prog(300, "imaging"), prog(600, "imaging")]
    assert rw_pfs(410, events, None, 900, "pfs_i") == Outcome(190, True)


def test_progression_on_start_day_is_ignored():
    events = [prog(410, "imaging")]
    assert rw_pfs(410, events, None, 900, "pfs_i") == Outcome(490, False)


def test_death_before_progression_is_event():
    events = [prog(800, "imaging")]
    assert rw_pfs(410, events, 700, 700, "pfs_i") == Outcome(290, True)


def test_no_progression_is_censored_at_last_alive():
    assert rw_pfs(410, [], None, 900, "pfs_i") == Outcome(490, False)


def test_censor_before_start_is_undefined():
    assert rw_pfs(410, [], None, 400, "pfs_i") == Outcome(None, None)


def test_source_filtering():
    events = [prog(500, "med_onc"), prog(600, "imaging")]
    assert rw_pfs(410, events, None, 900, "pfs_i") == Outcome(190, True)
    assert rw_pfs(410, events, None, 900, "pfs_m") == Outcome(90, True)
    assert rw_pfs(410, events, None, 900, "pfs_i_or_m") == Outcome(90, True)


def test_i_and_m_takes_later_of_first_each():
    events = [prog(500, "med_onc"), prog(600, "imaging")]
    assert rw_pfs(410, events, None, 900, "pfs_i_and_m") == Outcome(190, True)


def test_i_and_m_needs_both_sources():
    events = [prog(500, "med_onc")]
    assert rw_pfs(410, events, None, 900, "pfs_i_and_m") == Outcome(490, False)


def test_i_and_m_death_still_counts_when_one_source_missing():
    # Missing imaging removes the progression day only; PFS is progression
    # or death, so the death on day 700 is still the event.
    events = [prog(500, "med_onc")]
    assert rw_pfs(410, events, 700, 900, "pfs_i_and_m") == Outcome(290, True)


def test_no_event_and_no_censor_day_is_undefined():
    # No follow-up at all: nothing to measure, so undefined and counted in QA
    # rather than stopping a load.
    assert rw_pfs(410, [], None, None, "pfs_i") == Outcome(None, None)


@pytest.mark.parametrize("death_day", [400, 410])
def test_death_on_or_before_line_start_raises(death_day):
    # A line cannot start on or after the day of death; this is corrupt
    # input, not an undefined interval.
    with pytest.raises(ValueError):
        rw_pfs(410, [], death_day, 900, "pfs_i")


def test_non_progressing_assessment_is_not_event():
    events = [ev("assessment", 500, source="imaging", progressing=False)]
    assert rw_pfs(410, events, None, 900, "pfs_i") == Outcome(490, False)


def test_unknown_definition_raises():
    with pytest.raises(ValueError):
        rw_pfs(410, [], None, 900, "pfs_x")