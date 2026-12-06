"""Tests for kaplora.lines_build: events -> lines with their rwPFS outcomes.

Each test starts from a synthetic patient's GENIE-shaped rows, so the whole
chain (rows -> events -> lines -> outcomes) is checked against numbers worked
out by hand from the truth in genie/synthetic_cases.py.
"""

import pytest

from kaplora.genie.synthetic_cases import CASES
from kaplora.genie.transform import transform_patient
from kaplora.lines_build import DEFINITIONS, build_lines
from kaplora.rules.endpoints import Outcome

UNDEFINED = Outcome(None, None)
WITH_LINE_COUNT = [p.record_id for p in CASES if p.expect_metastatic_lines is not None]


@pytest.fixture
def lines_for(rows_for, drug_index):
    def build(record_id: str) -> list:
        got = transform_patient(rows_for(record_id), drug_index)
        return build_lines(got.events, got.advanced_disease_day, got.death_day, got.censor_day)

    return build


def _metastatic(built: list) -> list:
    return [b for b in built if b.line.line_no >= 1]


def test_the_four_prissmm_definitions():
    assert DEFINITIONS == ("pfs_i", "pfs_m", "pfs_i_or_m", "pfs_i_and_m")


@pytest.mark.parametrize("record_id", WITH_LINE_COUNT)
def test_metastatic_line_count_matches_the_truth(record_id, lines_for, truth):
    assert len(_metastatic(lines_for(record_id))) == truth(record_id).expect_metastatic_lines


def test_every_metastatic_line_has_all_four_outcomes_and_line_zero_has_none(lines_for):
    built = lines_for("SYN-G01")
    assert [b.line.line_no for b in built] == [0, 1, 2]
    assert built[0].outcomes == {}  # rwPFS is defined for metastatic lines only
    assert all(set(b.outcomes) == set(DEFINITIONS) for b in built[1:])


def test_relapse_then_two_lines(lines_for):
    # SYN-G01: adjuvant anastrozole 30-700; bone met day 700; line 1 starts 720,
    # imaging progression day 1090; line 2 starts 1110, progression day 1380;
    # no oncologist notes; last known alive day 1500.
    adjuvant, line1, line2 = lines_for("SYN-G01")
    assert (adjuvant.line.setting, adjuvant.line.end_day) == ("adjuvant", 700)
    assert line1.line.drug_ids == ["letrozole", "palbociclib"]
    assert line1.outcomes == {
        "pfs_i": Outcome(370, True),  # 1090 - 720
        "pfs_m": Outcome(780, False),  # no oncologist call: censored at 1500 - 720
        "pfs_i_or_m": Outcome(370, True),
        "pfs_i_and_m": Outcome(780, False),  # needs both sources; only one progressed
    }
    assert line2.outcomes["pfs_i_or_m"] == Outcome(270, True)  # 1380 - 1110
    # Each line points at the start of the next metastatic line.
    assert [b.next_line_start_day for b in (adjuvant, line1, line2)] == [720, 1110, None]


def test_oncologist_and_imaging_disagree_on_the_day(lines_for):
    # SYN-G10: line starts day 20; oncologist progression day 300, imaging day 400.
    (line,) = lines_for("SYN-G10")
    assert line.outcomes == {
        "pfs_i": Outcome(380, True),
        "pfs_m": Outcome(280, True),
        "pfs_i_or_m": Outcome(280, True),  # the earlier call
        "pfs_i_and_m": Outcome(380, True),  # the day both have progressed
    }


def test_still_on_treatment_is_censored_at_last_known_alive(lines_for):
    # SYN-G02: line starts day 20, no progression, last known alive day 1500.
    (line,) = lines_for("SYN-G02")
    assert line.line.end_day is None
    assert line.outcomes["pfs_i_or_m"] == Outcome(1480, False)


def test_death_without_progression_is_the_event(lines_for):
    # SYN-G16: line starts day 20, death day 260.
    (line,) = lines_for("SYN-G16")
    assert set(line.outcomes.values()) == {Outcome(240, True)}


def test_no_follow_up_after_line_start_is_undefined(lines_for):
    # SYN-G11: last known alive on the day the line starts.
    (line,) = lines_for("SYN-G11")
    assert set(line.outcomes.values()) == {UNDEFINED}
    assert line.after_death is False


def test_line_starting_after_death_is_flagged_with_undefined_outcomes(lines_for):
    # SYN-G12: source error. The endpoint rule refuses such a line; the build
    # keeps the line, leaves its outcomes undefined and flags it for QA.
    (line,) = lines_for("SYN-G12")
    assert line.after_death is True
    assert line.outcomes == dict.fromkeys(DEFINITIONS, UNDEFINED)


def test_redacted_drug_line_has_no_end(lines_for):
    # SYN-G07: letrozole 20-400, progression day 410, trial drug from day 420.
    _line1, line2 = lines_for("SYN-G07")
    assert line2.line.drug_ids == ["investigational_redacted"]
    assert line2.line.end_day is None  # the masked end day is not used


def test_switch_without_progression_merges_into_one_line(lines_for):
    # SYN-G15: palbociclib swapped for everolimus at day 210 with stable scans.
    (line,) = lines_for("SYN-G15")
    assert line.line.drug_ids == ["letrozole", "palbociclib", "everolimus"]
    assert line.line.regimen_ids == ["1", "2"]
    assert (line.line.start_day, line.line.end_day) == (20, 800)


def test_never_metastatic_has_only_the_adjuvant_line(lines_for):
    (line,) = lines_for("SYN-G03")
    assert (line.line.line_no, line.outcomes, line.next_line_start_day) == (0, {}, None)
