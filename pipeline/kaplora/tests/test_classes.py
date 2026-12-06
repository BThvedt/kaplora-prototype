"""Tests for kaplora.ontology.classes: which classes a drug belongs to."""

import pytest

from kaplora.ontology.classes import classes_by_drug
from kaplora.ontology.load import DEFAULT_ONTOLOGY_DIR, read_rows

# (from_id, to_id, relation), as in ontology/edges.csv.
EDGES = [
    ("letrozole", "class:aromatase_inhibitor", "member_of_class"),
    ("letrozole", "target:aromatase", "targets"),
    ("elacestrant", "class:oral_serd", "member_of_class"),
    ("class:oral_serd", "class:serd", "member_of_class"),
    ("trastuzumab_deruxtecan", "payload:deruxtecan", "has_payload"),
    ("trastuzumab_deruxtecan", "target:her2", "targets"),
    ("trastuzumab_deruxtecan", "modality:adc", "has_modality"),
    ("payload:deruxtecan", "payload_class:top1_payload", "member_of_class"),
    ("trastuzumab_emtansine", "payload:dm1", "has_payload"),
    ("payload:dm1", "payload_class:microtubule_payload", "member_of_class"),
    ("payload_class:microtubule_payload", "class:microtubule_agent", "member_of_class"),
    ("target:aromatase", "pathway:estrogen_signaling", "in_pathway"),
]


@pytest.fixture(scope="module")
def classes() -> dict[str, list[str]]:
    return classes_by_drug(EDGES)


def test_direct_class(classes):
    assert classes["letrozole"] == ["class:aromatase_inhibitor"]


def test_parent_class_is_included(classes):
    # An oral SERD is a SERD: a rule about SERDs must see elacestrant.
    assert classes["elacestrant"] == ["class:oral_serd", "class:serd"]


def test_adc_reaches_its_payload_class_but_the_payload_is_not_a_class(classes):
    assert classes["trastuzumab_deruxtecan"] == ["payload_class:top1_payload"]


def test_payload_class_can_have_a_parent_drug_class(classes):
    assert classes["trastuzumab_emtansine"] == [
        "class:microtubule_agent",
        "payload_class:microtubule_payload",
    ]


def test_targets_pathways_and_modalities_are_not_classes(classes):
    assert not any(
        c.startswith(("target:", "pathway:", "modality:", "payload:"))
        for found in classes.values() for c in found
    )


def test_only_drugs_are_keys(classes):
    assert set(classes) == {"letrozole", "elacestrant", "trastuzumab_deruxtecan", "trastuzumab_emtansine"}


def test_a_cycle_in_the_edges_does_not_hang():
    edges = [("x", "class:a", "member_of_class"), ("class:a", "class:b", "member_of_class"),
             ("class:b", "class:a", "member_of_class")]
    assert classes_by_drug(edges) == {"x": ["class:a", "class:b"]}


# --- against the committed ontology/edges.csv ------------------------------


@pytest.fixture(scope="module")
def real() -> dict[str, list[str]]:
    rows = read_rows(DEFAULT_ONTOLOGY_DIR / "edges.csv")
    return classes_by_drug([(r["from_id"], r["to_id"], r["relation"]) for r in rows])


def test_two_top1_payload_adcs_share_a_payload_class(real):
    # The ADC sequencing question: trastuzumab deruxtecan after sacituzumab govitecan.
    shared = set(real["trastuzumab_deruxtecan"]) & set(real["sacituzumab_govitecan"])
    assert shared == {"payload_class:top1_payload"}


def test_taxane_rolls_up_to_microtubule_agent(real):
    assert real["paclitaxel"] == ["class:microtubule_agent", "class:taxane"]
