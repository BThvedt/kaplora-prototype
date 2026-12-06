"""Which classes a drug belongs to, from the ontology edges. Pure: no I/O.

A drug's classes are every drug class and payload class reachable from it
through `member_of_class` and `has_payload` edges, at any depth: an oral
SERD is also a SERD, and an antibody-drug conjugate reaches its payload
class through its payload. The payload itself is not a class. Other
relations (targets, in_pathway, has_modality) are not followed.
"""

_FOLLOWED = frozenset({"member_of_class", "has_payload"})
_CLASS_PREFIXES = ("class:", "payload_class:")


def classes_by_drug(edges: list[tuple[str, str, str]]) -> dict[str, list[str]]:
    """drug_id -> sorted class ids. Edges are (from_id, to_id, relation).

    A drug is any from_id without a concept prefix (no colon). Drugs with no
    followed edge are absent; look up with .get(drug_id, []).
    """
    children: dict[str, list[str]] = {}
    for from_id, to_id, relation in edges:
        if relation in _FOLLOWED:
            children.setdefault(from_id, []).append(to_id)

    result: dict[str, list[str]] = {}
    for drug_id in children:
        if ":" in drug_id:
            continue
        seen: set[str] = set()
        queue = list(children[drug_id])
        while queue:  # `seen` also stops a cycle in the edges
            node = queue.pop()
            if node in seen:
                continue
            seen.add(node)
            queue.extend(children.get(node, []))
        result[drug_id] = sorted(n for n in seen if n.startswith(_CLASS_PREFIXES))
    return result
