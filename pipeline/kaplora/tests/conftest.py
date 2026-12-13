"""Shared fixtures for the GENIE transform tests."""

import pytest

from kaplora.genie import drugs, synthetic, synthetic_genomic
from kaplora.genie.synthetic_cases import CASES
from kaplora.genie.transform import PatientRows
from kaplora.ontology.load import DEFAULT_ONTOLOGY_DIR, read_rows

_BY_ID = {p.record_id: p for p in CASES}


@pytest.fixture(scope="session")
def drug_index() -> dict[str, str]:
    """Name index built from the committed ontology/drugs.csv."""
    return drugs.build_index(read_rows(DEFAULT_ONTOLOGY_DIR / "drugs.csv"))


@pytest.fixture(scope="session")
def truth():
    """Look up a hand-written synthetic patient by record id."""
    return _BY_ID.__getitem__


@pytest.fixture(scope="session")
def rows_for():
    """The GENIE-shaped rows one synthetic patient contributes, as the ETL
    receives them after grouping the files by record_id."""

    def build(record_id: str) -> PatientRows:
        p = _BY_ID[record_id]
        return PatientRows(
            patient=synthetic.rows("patient", p)[0],
            diagnoses=synthetic.rows("diagnosis", p),
            regimens=synthetic.rows("regimen", p),
            scans=synthetic.rows("imaging", p),
            visits=synthetic.rows("med_onc", p),
            markers=synthetic.rows("tumor_marker", p),
            panel_tests=synthetic.rows("panel_test", p),
            genomic=synthetic_genomic.sample_calls(p),
        )

    return build
