"""Tests for kaplora.genie.drugs: GENIE drug names -> ontology drug ids.

GENIE writes a drug as its name followed by synonyms in parentheses,
e.g. "Letrozole(CGS 20267,Femara)". Only the part before the parenthesis
is matched, against the ontology's preferred names and synonyms.
"""

import pytest

from kaplora.genie import drugs
from kaplora.genie import values as v
from kaplora.ontology.load import DEFAULT_ONTOLOGY_DIR, read_rows

# A cut-down ontology/drugs.csv: only the columns the index reads.
ROWS = [
    {"drug_id": "letrozole", "preferred_name": "letrozole", "synonyms": "Femara|CGS 20267"},
    {"drug_id": "goserelin", "preferred_name": "goserelin", "synonyms": "Zoladex|goserelin acetate"},
    {"drug_id": "nab_paclitaxel", "preferred_name": "nab-paclitaxel", "synonyms": "Abraxane|nab paclitaxel"},
    {"drug_id": "paclitaxel", "preferred_name": "paclitaxel", "synonyms": "Taxol"},
    {"drug_id": "doxorubicin", "preferred_name": "doxorubicin", "synonyms": "Adriamycin|doxorubicin HCl"},
    {"drug_id": "trastuzumab", "preferred_name": "trastuzumab", "synonyms": "Herceptin"},
    {"drug_id": "trastuzumab_emtansine", "preferred_name": "trastuzumab emtansine", "synonyms": "Kadcyla|T-DM1"},
    {"drug_id": "investigational_redacted", "preferred_name": "investigational drug (redacted)", "synonyms": ""},
]


@pytest.fixture(scope="module")
def index() -> dict[str, str]:
    return drugs.build_index(ROWS)


RESOLVE_CASES = [
    ("Letrozole(CGS 20267,Femara)", "letrozole"),
    ("Letrozole", "letrozole"),  # no parenthesis at all
    ("Paclitaxel (Anzatax,Taxol)", "paclitaxel"),  # space before "("
    ("  letrozole(Femara) ", "letrozole"),  # case and outer spaces do not matter
    ("Doxorubicin HCL(ADM,Adriamycin)", "doxorubicin"),  # salt form is an ontology synonym
    ("Nabpaclitaxel(ABI 007,Abraxane)", "nab_paclitaxel"),  # punctuation and spaces ignored
    # The longer name must not fall back to its first word.
    ("Trastuzumab Emtansine(Kadcyla,PRO132365)", "trastuzumab_emtansine"),
    ("Trastuzumab(ABP980,Herceptin)", "trastuzumab"),
]


@pytest.mark.parametrize("source_name,expected", RESOLVE_CASES)
def test_resolves_the_name_before_the_parenthesis(index, source_name, expected):
    assert drugs.resolve(source_name, index) == expected


def test_investigational_drug_is_the_redacted_node(index):
    # GENIE masks trial drugs under this one name; it is not a real drug.
    assert drugs.resolve("Investigational Drug", index) == "investigational_redacted"


def test_source_misspelling_resolves_through_the_alias_table(index):
    # "Goserlin" is the data guide's spelling; the alias lives with the GENIE
    # code, not in the curated ontology.
    assert drugs.resolve("Goserlin Acetate(Zoladex,ZDX)", index) == "goserelin"


UNRESOLVED_CASES = [
    ("Toremifene(Farestone)", "unresolved:toremifene"),
    ("Megestrol Acetate(Megace,Megestat)", "unresolved:megestrol_acetate"),
    ("Other NOS", "unresolved:other_nos"),
    # A synonym inside the parentheses is not used: "Herceptin" here does not
    # make this trastuzumab.
    ("Somethingmab(Herceptin)", "unresolved:somethingmab"),
]


@pytest.mark.parametrize("source_name,expected", UNRESOLVED_CASES)
def test_unknown_name_becomes_unresolved_slug(index, source_name, expected):
    assert drugs.resolve(source_name, index) == expected


@pytest.mark.parametrize("blank", ["", "   ", "(Femara)"])
def test_blank_name_raises(index, blank):
    # An empty drug slot is skipped by the caller; reaching here is a bug.
    with pytest.raises(ValueError):
        drugs.resolve(blank, index)


def test_index_rejects_two_drugs_sharing_a_name():
    rows = ROWS + [{"drug_id": "other", "preferred_name": "Other", "synonyms": "FEMARA"}]
    with pytest.raises(ValueError, match="femara"):
        drugs.build_index(rows)


def test_index_allows_a_drug_to_repeat_its_own_name():
    rows = [{"drug_id": "x", "preferred_name": "Drug X", "synonyms": "drug-x|DrugX"}]
    assert drugs.build_index(rows) == {"drugx": "x"}


# --- against the committed ontology/drugs.csv ------------------------------


@pytest.fixture(scope="module")
def real_index() -> dict[str, str]:
    return drugs.build_index(read_rows(DEFAULT_ONTOLOGY_DIR / "drugs.csv"))


@pytest.mark.parametrize("drug_id,source_name", sorted(v.DRUG_SOURCE_NAMES.items()))
def test_synthetic_drug_names_resolve_in_the_real_ontology(real_index, drug_id, source_name):
    assert drugs.resolve(source_name, real_index) == drug_id


def test_drug_missing_from_the_real_ontology_is_unresolved(real_index):
    assert drugs.resolve(v.DRUG_NOT_IN_ONTOLOGY, real_index) == "unresolved:toremifene"
