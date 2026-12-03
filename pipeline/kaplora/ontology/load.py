"""Ontology loader: ontology/*.csv -> drugs, concepts, edges, ontology_versions.

CSV conventions are in docs/ontology-seed.md; the tables in docs/stores.md.

A load truncates and reloads the three tables in one transaction and records
a version, `onto-<first 12 hex of the content hash>`. The content hash is a
sha256 over the three source files in the order drugs, concepts, edges; for
each file it takes the file name, a NUL byte, the byte length in decimal, a
NUL byte, then the raw bytes. Raw bytes mean a note or comment edit is a new
version: a version names a specific set of committed files.

Run: `uv run python -m kaplora.ontology.load` from pipeline/.
"""
import argparse
import csv
import hashlib
import logging
import os
from pathlib import Path

import psycopg

log = logging.getLogger(__name__)

DEFAULT_DATABASE_URL = "postgresql://kaplora:kaplora@localhost:5432/kaplora"
DEFAULT_ONTOLOGY_DIR = Path(__file__).resolve().parents[3] / "ontology"

# File name -> required header. edges.csv `notes` is read and then dropped.
COLUMNS = {
    "drugs.csv": ["drug_id", "preferred_name", "rxnorm_cui", "ncit_code",
                  "synonyms", "route", "notes"],
    "concepts.csv": ["concept_id", "concept_type", "name", "notes"],
    "edges.csv": ["from_id", "to_id", "relation", "notes"],
}
# Mirrors the CHECKs in db/006_ontology.sql. Concept type -> id prefix.
CONCEPT_PREFIX = {
    "target": "target:", "pathway": "pathway:", "payload": "payload:",
    "payload_class": "payload_class:", "drug_class": "class:",
    "regimen": "regimen:", "modality": "modality:",
}
# Relation -> concept types it may point at.
RELATION_TO_TYPES = {
    "targets": {"target"},
    "in_pathway": {"pathway"},
    "has_payload": {"payload"},
    "member_of_class": {"drug_class", "payload_class"},
    "component_of": {"regimen"},
    "has_modality": {"modality"},
}


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def read_rows(path: Path) -> list[dict[str, str]]:
    """Rows as dicts keyed by the header. Lines starting with # are skipped."""
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    with open(path, encoding="utf-8", newline="") as f:
        for line_no, line in enumerate(f, start=1):
            if line.startswith("#") or not line.strip():
                continue
            cells = next(csv.reader([line]))
            where = f"{path.name} line {line_no}"
            if any(cell != cell.strip() for cell in cells):
                raise ValueError(f"{where}: whitespace around a cell")
            if header is None:
                header = cells
            elif len(cells) != len(header):
                raise ValueError(
                    f"{where}: {len(cells)} fields, expected {len(header)} "
                    "(an unquoted comma in a note?)")
            else:
                rows.append(dict(zip(header, cells)))
    if header is None:
        raise ValueError(f"{path.name}: no header row")
    return rows


def split_synonyms(cell: str) -> list[str]:
    """Pipe-separated list; no spaces around the pipe, no empty items."""
    if cell == "":
        return []
    parts = cell.split("|")
    if any(part == "" or part != part.strip() for part in parts):
        raise ValueError(f"bad synonym list {cell!r}: empty item or space around a pipe")
    return parts


def read_ontology(ontology_dir: Path) -> tuple[list[dict], list[dict], list[dict]]:
    """(drugs, concepts, edges). Synonyms become lists; edge notes are dropped."""
    tables = []
    for name, columns in COLUMNS.items():
        rows = read_rows(ontology_dir / name)
        with open(ontology_dir / name, encoding="utf-8", newline="") as f:
            header = next(csv.reader(l for l in f if not l.startswith("#")))
        if header != columns:
            raise ValueError(f"{name}: header is {header}, expected {columns}")
        tables.append(rows)
    drugs, concepts, edges = tables
    for d in drugs:
        d["synonyms"] = split_synonyms(d["synonyms"])
    edges = [{k: e[k] for k in ("from_id", "to_id", "relation")} for e in edges]
    return drugs, concepts, edges


def validate(drugs: list[dict], concepts: list[dict], edges: list[dict]) -> None:
    """Raise ValueError listing every problem found; return None if clean."""
    errors: list[str] = []
    for d in drugs:
        for field in ("drug_id", "preferred_name"):
            if not d[field]:
                errors.append(f"drug row with blank {field}: {d}")
    drug_ids = [d["drug_id"] for d in drugs]
    concept_type = {c["concept_id"]: c["concept_type"] for c in concepts}
    concept_ids = [c["concept_id"] for c in concepts]
    for kind, ids in (("drug_id", drug_ids), ("concept_id", concept_ids)):
        for i in sorted({i for i in ids if ids.count(i) > 1}):
            errors.append(f"duplicate {kind} {i!r}")
    for i in sorted(set(drug_ids) & set(concept_ids)):
        errors.append(f"{i!r} is both a drug_id and a concept_id")

    for c in concepts:
        cid, ctype = c["concept_id"], c["concept_type"]
        if ctype not in CONCEPT_PREFIX:
            errors.append(f"concept {cid!r}: unknown concept_type {ctype!r}")
        elif not cid.startswith(CONCEPT_PREFIX[ctype]):
            errors.append(f"concept {cid!r}: prefix does not match type {ctype!r} "
                          f"(expected {CONCEPT_PREFIX[ctype]!r})")

    # every name a source could use must resolve to exactly one drug
    owner: dict[str, str] = {}
    for d in drugs:
        for name in (d["drug_id"], d["preferred_name"], *d["synonyms"]):
            first = owner.setdefault(name.lower(), d["drug_id"])
            if first != d["drug_id"]:
                errors.append(f"name {name!r} is claimed by {first!r} and {d['drug_id']!r}")

    seen: set[tuple[str, str, str]] = set()
    for e in edges:
        key = (e["from_id"], e["to_id"], e["relation"])
        label = " -> ".join(key[:2]) + f" ({key[2]})"
        if key in seen:
            errors.append(f"duplicate edge {label}")
        seen.add(key)
        if e["from_id"] not in concept_type and e["from_id"] not in drug_ids:
            errors.append(f"edge {label}: from_id {e['from_id']!r} is not a drug or concept")
        if e["relation"] not in RELATION_TO_TYPES:
            errors.append(f"edge {label}: unknown relation {e['relation']!r}")
        if e["to_id"] not in concept_type:
            errors.append(f"edge {label}: to_id {e['to_id']!r} is not a concept")
        elif concept_type[e["to_id"]] not in RELATION_TO_TYPES.get(e["relation"], set()) \
                and e["relation"] in RELATION_TO_TYPES:
            errors.append(f"edge {label}: {e['relation']} cannot point at a "
                          f"{concept_type[e['to_id']]}")
    if errors:
        raise ValueError("ontology is not valid:\n  " + "\n  ".join(errors))


def content_hash(paths: list[Path]) -> str:
    """sha256 hex over the files in order; recipe in the module docstring."""
    h = hashlib.sha256()
    for path in paths:
        data = path.read_bytes()
        h.update(path.name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


def load(conn: psycopg.Connection, ontology_dir: Path) -> str:
    """Validate and load; return the version. Does NOT commit: the caller
    commits, so the reload and the version flip are one transaction."""
    drugs, concepts, edges = read_ontology(ontology_dir)
    validate(drugs, concepts, edges)
    digest = content_hash([ontology_dir / name for name in COLUMNS])
    version = f"onto-{digest[:12]}"
    with conn.cursor() as cur:
        cur.execute("TRUNCATE drugs, concepts, edges")
        cur.executemany(
            "INSERT INTO drugs (drug_id, preferred_name, rxnorm_cui, ncit_code,"
            " synonyms, route, notes) VALUES (%s, %s, %s, %s, %s::text[], %s, %s)",
            [(d["drug_id"], d["preferred_name"], d["rxnorm_cui"] or None,
              d["ncit_code"] or None, d["synonyms"], d["route"] or None,
              d["notes"] or None) for d in drugs])
        cur.executemany(
            "INSERT INTO concepts (concept_id, concept_type, name, notes)"
            " VALUES (%s, %s, %s, %s)",
            [(c["concept_id"], c["concept_type"], c["name"], c["notes"] or None)
             for c in concepts])
        cur.executemany(
            "INSERT INTO edges (from_id, to_id, relation) VALUES (%s, %s, %s)",
            [(e["from_id"], e["to_id"], e["relation"]) for e in edges])
        # is_current is the one mutable field on a version row (sql.md)
        cur.execute("UPDATE ontology_versions SET is_current = false WHERE is_current")
        cur.execute(
            "INSERT INTO ontology_versions (version, content_hash, is_current)"
            " VALUES (%s, %s, true)"
            " ON CONFLICT (version) DO UPDATE SET is_current = true",
            (version, digest))
    log.info("loaded %s: %d drugs, %d concepts, %d edges",
             version, len(drugs), len(concepts), len(edges))
    return version


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the ontology CSVs into Postgres.")
    parser.add_argument("--ontology-dir", type=Path, default=DEFAULT_ONTOLOGY_DIR)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with psycopg.connect(database_url()) as conn:  # commits on clean exit
        load(conn, args.ontology_dir)


if __name__ == "__main__":
    main()
