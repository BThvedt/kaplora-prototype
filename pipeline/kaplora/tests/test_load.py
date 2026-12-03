from pathlib import Path

import pytest

from kaplora.ontology.load import (
    content_hash,
    read_ontology,
    read_rows,
    split_synonyms,
    validate,
)

# tests/ -> kaplora/ -> pipeline/ -> repo root
ONTOLOGY_DIR = Path(__file__).resolve().parents[3] / "ontology"


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


# --- small valid ontology that each validation test breaks in one way -------

def drug(drug_id, synonyms=None, preferred_name=None):
    return {
        "drug_id": drug_id,
        "preferred_name": preferred_name or drug_id,
        "rxnorm_cui": "",
        "ncit_code": "",
        "synonyms": synonyms or [],
        "route": "oral",
        "notes": "",
    }


def concept(concept_id, concept_type):
    return {"concept_id": concept_id, "concept_type": concept_type,
            "name": concept_id, "notes": ""}


def edge(from_id, to_id, relation):
    return {"from_id": from_id, "to_id": to_id, "relation": relation}


def valid():
    drugs = [drug("fulvestrant", ["Faslodex"]), drug("tamoxifen", ["Nolvadex"])]
    concepts = [
        concept("target:estrogen_receptor", "target"),
        concept("pathway:estrogen_signaling", "pathway"),
    ]
    edges = [
        edge("fulvestrant", "target:estrogen_receptor", "targets"),
        edge("tamoxifen", "target:estrogen_receptor", "targets"),
        edge("target:estrogen_receptor", "pathway:estrogen_signaling", "in_pathway"),
    ]
    return drugs, concepts, edges


# --- read_rows ---------------------------------------------------------------

def test_read_rows_skips_comment_lines(tmp_path):
    p = write(tmp_path / "c.csv",
              "concept_id,concept_type,name,notes\n"
              "# Targets\n"
              "target:her2,target,HER2 (ERBB2),\n")
    assert read_rows(p) == [{"concept_id": "target:her2", "concept_type": "target",
                             "name": "HER2 (ERBB2)", "notes": ""}]


def test_read_rows_skips_comment_lines_above_the_header(tmp_path):
    # each CSV starts with comment rows documenting its conventions
    p = write(tmp_path / "c.csv",
              "# Lines starting with # are skipped, even with commas, like this.\n"
              "# Second comment row.\n"
              "concept_id,concept_type,name,notes\n"
              "target:her2,target,HER2 (ERBB2),\n")
    assert read_rows(p) == [{"concept_id": "target:her2", "concept_type": "target",
                             "name": "HER2 (ERBB2)", "notes": ""}]


def test_read_rows_keeps_hash_inside_a_cell(tmp_path):
    # Only a line that STARTS with # is a comment; pandas' comment='#' would
    # cut this row short, which is why the loader uses the csv module.
    p = write(tmp_path / "c.csv",
              "concept_id,concept_type,name,notes\n"
              "target:her2,target,HER2,see note #2\n")
    assert read_rows(p)[0]["notes"] == "see note #2"


@pytest.mark.parametrize("line", [
    "target:her2,target,HER2",             # too few fields
    "target:her2,target,HER2,note,extra",  # too many: an unquoted comma in a note
])
def test_read_rows_rejects_wrong_field_count(tmp_path, line):
    p = write(tmp_path / "c.csv", "concept_id,concept_type,name,notes\n" + line + "\n")
    with pytest.raises(ValueError, match="c.csv"):
        read_rows(p)


@pytest.mark.parametrize("line", [
    "target:her2 ,target,HER2,",    # trailing space would make a different id
    "target:her2, target,HER2,",    # space after the comma, typed out of habit
])
def test_read_rows_rejects_whitespace_around_a_cell(tmp_path, line):
    p = write(tmp_path / "c.csv", "concept_id,concept_type,name,notes\n" + line + "\n")
    with pytest.raises(ValueError, match="whitespace"):
        read_rows(p)


# --- split_synonyms ----------------------------------------------------------

@pytest.mark.parametrize("cell, expected", [
    ("Enhertu|T-DXd|DS-8201", ["Enhertu", "T-DXd", "DS-8201"]),
    ("Perjeta", ["Perjeta"]),
    ("", []),                               # investigational_redacted has none
])
def test_split_synonyms(cell, expected):
    assert split_synonyms(cell) == expected


def test_split_synonyms_rejects_space_around_pipe():
    # The convention is no spaces around the pipe; a stray space would become
    # part of the synonym and silently never match.
    with pytest.raises(ValueError):
        split_synonyms("Enhertu | T-DXd")


# --- read_ontology -----------------------------------------------------------

def test_read_ontology_drops_edge_notes_and_splits_synonyms(tmp_path):
    write(tmp_path / "drugs.csv",
          "drug_id,preferred_name,rxnorm_cui,ncit_code,synonyms,route,notes\n"
          "fulvestrant,fulvestrant,,,Faslodex|ICI 182780,im,Injectable SERD\n")
    write(tmp_path / "concepts.csv",
          "concept_id,concept_type,name,notes\n"
          "target:estrogen_receptor,target,Estrogen receptor alpha (ESR1),\n")
    write(tmp_path / "edges.csv",
          "from_id,to_id,relation,notes\n"
          "fulvestrant,target:estrogen_receptor,targets,curation note\n")
    drugs, concepts, edges = read_ontology(tmp_path)
    assert drugs[0]["synonyms"] == ["Faslodex", "ICI 182780"]
    assert concepts[0]["concept_type"] == "target"
    # notes on edges are for curation only; the edges table has no such column
    assert edges == [edge("fulvestrant", "target:estrogen_receptor", "targets")]


def test_read_ontology_rejects_wrong_header(tmp_path):
    # a renamed column must name the file, not surface as a KeyError later
    write(tmp_path / "drugs.csv",
          "drug_id,name,rxnorm_cui,ncit_code,synonyms,route,notes\n")
    write(tmp_path / "concepts.csv", "concept_id,concept_type,name,notes\n")
    write(tmp_path / "edges.csv", "from_id,to_id,relation,notes\n")
    with pytest.raises(ValueError, match="drugs.csv"):
        read_ontology(tmp_path)


# --- validate ----------------------------------------------------------------

def test_validate_accepts_valid_ontology():
    validate(*valid())


def test_validate_accepts_concept_to_concept_edge():
    # class -> parent class and payload -> payload class are concept-to-concept
    drugs, concepts, edges = valid()
    concepts += [concept("class:taxane", "drug_class"),
                 concept("class:microtubule_agent", "drug_class")]
    edges.append(edge("class:taxane", "class:microtubule_agent", "member_of_class"))
    validate(drugs, concepts, edges)


def test_validate_rejects_unknown_from_id():
    drugs, concepts, edges = valid()
    edges.append(edge("fulvestrnat", "target:estrogen_receptor", "targets"))
    with pytest.raises(ValueError, match="fulvestrnat"):
        validate(drugs, concepts, edges)


def test_validate_rejects_to_id_that_is_not_a_concept():
    # every relation points at a concept; a drug can never be an edge target
    drugs, concepts, edges = valid()
    edges.append(edge("fulvestrant", "tamoxifen", "member_of_class"))
    with pytest.raises(ValueError, match="tamoxifen"):
        validate(drugs, concepts, edges)


def test_validate_rejects_drug_id_equal_to_concept_id():
    drugs, concepts, edges = valid()
    concepts.append(concept("fulvestrant", "drug_class"))
    with pytest.raises(ValueError, match="fulvestrant"):
        validate(drugs, concepts, edges)


@pytest.mark.parametrize("which", ["drug", "concept"])
def test_validate_rejects_duplicate_id(which):
    drugs, concepts, edges = valid()
    if which == "drug":
        drugs.append(drug("fulvestrant"))
    else:
        concepts.append(concept("target:estrogen_receptor", "target"))
    with pytest.raises(ValueError, match="duplicate"):
        validate(drugs, concepts, edges)


def test_validate_rejects_duplicate_edge():
    drugs, concepts, edges = valid()
    edges.append(edge("fulvestrant", "target:estrogen_receptor", "targets"))
    with pytest.raises(ValueError, match="duplicate"):
        validate(drugs, concepts, edges)


def test_validate_rejects_synonym_claimed_by_two_drugs():
    # A source spelling must resolve to exactly one drug; case is ignored
    # because the ETL will match case-insensitively.
    drugs, concepts, edges = valid()
    drugs[1]["synonyms"].append("faslodex")
    with pytest.raises(ValueError, match="(?i)faslodex"):
        validate(drugs, concepts, edges)


def test_validate_rejects_synonym_equal_to_another_drugs_name():
    # 'tamoxifen' as a synonym of fulvestrant would make the name ambiguous
    drugs, concepts, edges = valid()
    drugs[0]["synonyms"].append("Tamoxifen")
    with pytest.raises(ValueError, match="(?i)tamoxifen"):
        validate(drugs, concepts, edges)


def test_validate_rejects_unknown_concept_type():
    drugs, concepts, edges = valid()
    concepts.append(concept("gene:esr1", "gene"))
    with pytest.raises(ValueError, match="gene"):
        validate(drugs, concepts, edges)


def test_validate_accepts_payload_concept_type():
    # payload is its own type, separate from payload_class (decisions.md)
    drugs, concepts, edges = valid()
    concepts.append(concept("payload:deruxtecan", "payload"))
    validate(drugs, concepts, edges)


def test_validate_rejects_unknown_relation():
    drugs, concepts, edges = valid()
    edges.append(edge("fulvestrant", "pathway:estrogen_signaling", "inhibits"))
    with pytest.raises(ValueError, match="inhibits"):
        validate(drugs, concepts, edges)


@pytest.mark.parametrize("to_id, to_type, relation", [
    # Both ids exist, so these would load, and the overlap walk would
    # silently return different shared nodes.
    ("class:serd", "drug_class", "targets"),                        # targets -> a class
    ("payload_class:top1_payload", "payload_class", "has_payload"),  # payload class, not the payload
    ("target:her2", "target", "member_of_class"),
    ("pathway:cell_cycle", "pathway", "has_modality"),
    ("target:her2", "target", "in_pathway"),
])
def test_validate_rejects_relation_pointing_at_wrong_concept_type(to_id, to_type, relation):
    drugs, concepts, edges = valid()
    concepts.append(concept(to_id, to_type))
    edges.append(edge("fulvestrant", to_id, relation))
    with pytest.raises(ValueError, match=relation):
        validate(drugs, concepts, edges)


@pytest.mark.parametrize("concept_id, concept_type", [
    ("class:taxane", "target"),          # prefix says class, type says target
    ("taxane", "drug_class"),            # prefix forgotten
    ("payload:top1_payload", "payload_class"),  # the payload / payload class mix-up
])
def test_validate_rejects_prefix_that_does_not_match_type(concept_id, concept_type):
    drugs, concepts, edges = valid()
    concepts.append(concept(concept_id, concept_type))
    with pytest.raises(ValueError, match="prefix"):
        validate(drugs, concepts, edges)


@pytest.mark.parametrize("field", ["drug_id", "preferred_name"])
def test_validate_rejects_blank_required_drug_field(field):
    drugs, concepts, edges = valid()
    drugs[1][field] = ""
    with pytest.raises(ValueError, match=field):
        validate(drugs, concepts, edges)


# --- content_hash ------------------------------------------------------------

def test_content_hash_is_stable_and_shaped(tmp_path):
    a = write(tmp_path / "a.csv", "x\n1\n")
    b = write(tmp_path / "b.csv", "y\n2\n")
    h = content_hash([a, b])
    assert h == content_hash([a, b])
    assert len(h) == 64 and set(h) <= set("0123456789abcdef")  # sha256 hex


def test_content_hash_changes_when_any_file_changes(tmp_path):
    a = write(tmp_path / "a.csv", "x\n1\n")
    b = write(tmp_path / "b.csv", "y\n2\n")
    before = content_hash([a, b])
    # Raw bytes are hashed, so even a note or comment edit is a new version:
    # a version names a specific set of committed files.
    write(b, "y\n2\n# a comment\n")
    assert content_hash([a, b]) != before


def test_content_hash_does_not_confuse_file_boundaries(tmp_path):
    # Moving bytes from the end of one file to the start of the next must
    # change the hash, so file names and lengths are part of what is hashed.
    a = write(tmp_path / "a.csv", "ab")
    b = write(tmp_path / "b.csv", "c")
    first = content_hash([a, b])
    write(a, "a")
    write(b, "bc")
    assert content_hash([a, b]) != first


# --- the committed seed ------------------------------------------------------

def test_committed_seed_parses_and_validates():
    drugs, concepts, edges = read_ontology(ONTOLOGY_DIR)
    validate(drugs, concepts, edges)
    assert (len(drugs), len(concepts), len(edges)) == (38, 42, 114)


def test_committed_seed_has_one_drug_without_edges():
    # the GENIE redaction placeholder is the only drug with no mechanism
    drugs, _, edges = read_ontology(ONTOLOGY_DIR)
    with_edges = {e["from_id"] for e in edges}
    assert [d["drug_id"] for d in drugs if d["drug_id"] not in with_edges] == [
        "investigational_redacted"
    ]
