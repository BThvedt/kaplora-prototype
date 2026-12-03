"""Mechanism overlap between two drugs: the ontology nodes both can reach.

The rule and its reasoning are in docs/stores.md (Ontology). The audit
(Phase 3) ranks the returned node types; this module only finds them.
"""
from dataclasses import dataclass

import psycopg

# Longest meaningful chain is drug -> payload -> payload class -> parent
# class; see docs/stores.md before changing.
MAX_DEPTH = 3

# Walks every relation except has_modality, from both drugs at once. Keeps the
# shortest path per (drug, node), ties broken by path order, then returns the
# nodes reached from both. The depth cap also ends the walk if edges cycle.
_SHARED_SQL = """
WITH RECURSIVE walk (start_id, node_id, depth, path) AS (
    SELECT e.from_id, e.to_id, 1, ARRAY[e.from_id, e.to_id]
    FROM edges e
    WHERE e.from_id IN (%(a)s, %(b)s) AND e.relation <> 'has_modality'
  UNION ALL
    SELECT w.start_id, e.to_id, w.depth + 1, w.path || e.to_id
    FROM walk w JOIN edges e ON e.from_id = w.node_id
    WHERE e.relation <> 'has_modality' AND w.depth < %(max_depth)s
),
best AS (
    SELECT DISTINCT ON (start_id, node_id) start_id, node_id, path
    FROM walk
    ORDER BY start_id, node_id, depth, path
)
SELECT c.concept_id, c.concept_type, a.path, b.path
FROM best a
JOIN best b ON b.node_id = a.node_id
JOIN concepts c ON c.concept_id = a.node_id
WHERE a.start_id = %(a)s AND b.start_id = %(b)s
ORDER BY c.concept_id
"""


@dataclass(frozen=True)
class SharedNode:
    concept_id: str
    concept_type: str
    path_a: tuple[str, ...]   # drug_a ... concept_id, shortest
    path_b: tuple[str, ...]   # drug_b ... concept_id, shortest


def shared_nodes(conn: psycopg.Connection, drug_a: str, drug_b: str) -> list[SharedNode]:
    """Every node reachable from both drugs within MAX_DEPTH, once each,
    ordered by concept_id. Raises ValueError for the same drug twice or an
    unknown drug id, so a typo never reads as "no overlap"."""
    if drug_a == drug_b:
        raise ValueError(f"overlap needs two different drugs, got {drug_a!r} twice")
    with conn.cursor() as cur:
        cur.execute("SELECT drug_id FROM drugs WHERE drug_id IN (%s, %s)", (drug_a, drug_b))
        known = {row[0] for row in cur.fetchall()}
        unknown = [d for d in (drug_a, drug_b) if d not in known]
        if unknown:
            raise ValueError(f"unknown drug_id: {', '.join(unknown)}")
        cur.execute(_SHARED_SQL, {"a": drug_a, "b": drug_b, "max_depth": MAX_DEPTH})
        return [SharedNode(cid, ctype, tuple(path_a), tuple(path_b))
                for cid, ctype, path_a, path_b in cur.fetchall()]
