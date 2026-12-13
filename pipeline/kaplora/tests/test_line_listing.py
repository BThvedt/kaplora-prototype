"""Tests for kaplora.genie.line_listing: the per-patient reconciliation
listing, written only under data/."""

import pytest

from kaplora.genie import synthetic
from kaplora.genie.line_listing import DATA_DIR, listing_rows, write_listing
from kaplora.genie.synthetic_cases import CASES


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    path = tmp_path_factory.mktemp("genie")
    synthetic.write_files(CASES, path)
    return path


def test_restart_after_a_break_is_listed_as_merged_after_break(data_dir):
    g06 = [r for r in listing_rows(data_dir) if r["record_id"] == "SYN-G06"]
    assert [(r["regimen_id"], r["start_day"], r["end_day"], r["line_no"], r["placement"]) for r in g06] == [
        ("1", 15, 300, 1, "line_start"), ("2", 420, 600, 1, "merged_after_break"),
    ]


def test_skipped_patients_are_not_listed(data_dir):
    assert not {"SYN-G13", "SYN-G14"} & {r["record_id"] for r in listing_rows(data_dir)}


def test_listing_outside_data_is_refused(data_dir, tmp_path):
    # It names record ids: only the gitignored data/ folder may hold it.
    with pytest.raises(ValueError, match="record ids"):
        write_listing(data_dir, tmp_path / "lines.csv")


def test_data_dir_is_the_repository_data_folder():
    assert DATA_DIR.name == "data" and (DATA_DIR.parent / "pipeline").is_dir()
