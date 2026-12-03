"""Smoke test for the ontology seed: the acceptance check in
docs/ontology-seed.md. Needs the Compose Postgres; skipped if it is down.

The fixture loads the committed CSVs inside one transaction and rolls back,
so the dev database is left exactly as it was.
"""
from pathlib import Path

import psycopg
import pytest

from kaplora.ontology.load import database_url, load
from kaplora.ontology.overlap import MAX_DEPTH, SharedNode, shared_nodes

ONTOLOGY_DIR = Path(__file__).resolve().parents[3] / "ontology"


@pytest.fixture(scope="module")
def conn():
    try:
        connection = psycopg.connect(database_url(), connect_timeout=2)
    except psycopg.OperationalError as exc:
        pytest.skip("ONTOLOGY SMOKE TEST NOT RUN: Postgres not reachable. "
                    f"Start it with 'docker compose up -d' and rerun. ({exc})")
    try:
        load(connection, ONTOLOGY_DIR)   # does not commit
        yield connection
    finally:
        connection.rollback()
        connection.close()


def ids(nodes: list[SharedNode]) -> set[str]:
    return {n.concept_id for n in nodes}


def test_load_did_not_commit(conn):
    # The fixture relies on load() leaving its transaction open. An uncommitted
    # TRUNCATE holds an exclusive lock on drugs, so a second session cannot
    # read it. If load() ever commits, this read succeeds and the test fails.
    with psycopg.connect(database_url(), autocommit=True) as other:
        other.execute("SET lock_timeout = '300ms'")
        with pytest.raises(psycopg.errors.LockNotAvailable):
            other.execute("SELECT count(*) FROM drugs")


def test_max_depth():
    # docs/stores.md: the longest meaningful chain is three hops
    assert MAX_DEPTH == 3


@pytest.mark.parametrize("drug_a, drug_b, expected", [
    # --- the three-mismatch demo cases ---
    # same target; the class and pathway come back too, the audit ranks them
    ("fulvestrant", "imlunestrant",
     {"target:estrogen_receptor", "pathway:estrogen_signaling", "class:serd"}),
    # oral SERD reaches class:serd through its parent edge (depth 2)
    ("elacestrant", "fulvestrant",
     {"target:estrogen_receptor", "pathway:estrogen_signaling", "class:serd"}),
    # different targets (AKT, PI3K-alpha) in the same pathway: two hops each
    ("capivasertib", "inavolisib", {"pathway:pi3k_akt_mtor"}),
    # different antibody targets (HER2, TROP2), identical payload
    ("trastuzumab_deruxtecan", "datopotamab_deruxtecan",
     {"payload:deruxtecan", "payload_class:top1_payload"}),
    # --- the rest of the acceptance table ---
    # different payloads (DXd, SN-38) of the same class: class only
    ("trastuzumab_deruxtecan", "sacituzumab_govitecan",
     {"payload_class:top1_payload"}),
    # taxane vs non-taxane: joined only by the parent class
    ("paclitaxel", "eribulin", {"class:microtubule_agent"}),
    # DM1 payload reaches the parent at depth 3; payload_class:microtubule_payload
    # and class:microtubule_inhibitor are different nodes and must not be confused
    ("trastuzumab_emtansine", "eribulin", {"class:microtubule_agent"}),
    # fluoropyrimidines are antimetabolites
    ("capecitabine", "gemcitabine", {"class:antimetabolite"}),
    # GnRH agonists act at the pituitary, not in tumor ER signaling
    ("goserelin", "fulvestrant", set()),
    # both small molecules, nothing mechanistic in common: modality is not walked
    ("letrozole", "palbociclib", set()),
])
def test_shared_node_sets(conn, drug_a, drug_b, expected):
    assert ids(shared_nodes(conn, drug_a, drug_b)) == expected


def test_overlap_is_symmetric(conn):
    forward = shared_nodes(conn, "trastuzumab_emtansine", "eribulin")
    back = shared_nodes(conn, "eribulin", "trastuzumab_emtansine")
    assert ids(forward) == ids(back)
    assert forward[0].path_a == back[0].path_b


def test_each_shared_node_is_returned_once(conn):
    # imlunestrant reaches estrogen_signaling only one way, but class:serd and
    # the target are both shared; no node may appear twice
    nodes = shared_nodes(conn, "fulvestrant", "imlunestrant")
    assert len(nodes) == len(ids(nodes))


def test_shared_node_carries_type_and_shortest_paths(conn):
    (node,) = shared_nodes(conn, "trastuzumab_emtansine", "eribulin")
    assert node == SharedNode(
        concept_id="class:microtubule_agent",
        concept_type="drug_class",
        path_a=("trastuzumab_emtansine", "payload:dm1",
                "payload_class:microtubule_payload", "class:microtubule_agent"),
        path_b=("eribulin", "class:microtubule_inhibitor", "class:microtubule_agent"),
    )


def test_direct_target_path_is_one_hop(conn):
    by_id = {n.concept_id: n for n in shared_nodes(conn, "fulvestrant", "imlunestrant")}
    target = by_id["target:estrogen_receptor"]
    assert target.concept_type == "target"
    assert target.path_a == ("fulvestrant", "target:estrogen_receptor")
    assert target.path_b == ("imlunestrant", "target:estrogen_receptor")


def test_results_are_ordered_by_concept_id(conn):
    # deterministic output, so audit results are reproducible
    nodes = shared_nodes(conn, "fulvestrant", "imlunestrant")
    assert [n.concept_id for n in nodes] == sorted(ids(nodes))


def test_modality_is_never_a_shared_node(conn):
    # both have has_modality -> modality:adc; loaded, but not walked
    nodes = shared_nodes(conn, "trastuzumab_deruxtecan", "trastuzumab_emtansine")
    assert ids(nodes) == {"target:her2"}


def test_same_drug_raises(conn):
    with pytest.raises(ValueError):
        shared_nodes(conn, "fulvestrant", "fulvestrant")


def test_unknown_drug_raises(conn):
    # a typo must not look like "no overlap"
    with pytest.raises(ValueError, match="fulvestrnat"):
        shared_nodes(conn, "fulvestrnat", "imlunestrant")
