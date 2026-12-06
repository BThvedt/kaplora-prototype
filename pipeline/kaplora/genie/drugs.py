"""GENIE drug names -> ontology drug ids. Pure: no I/O.

GENIE writes a drug as its name followed by synonyms in parentheses, e.g.
"Letrozole(CGS 20267,Femara)".

1. Only the text before the first "(" is used. The synonyms inside the
   parentheses are ignored: matching on them could silently pick the wrong
   drug for a combination product or a shared code.
2. Names are compared with case, spaces and punctuation removed, against
   every preferred name and synonym in ontology/drugs.csv.
3. "Investigational Drug" (a masked trial drug) is investigational_redacted.
4. A source misspelling listed in values.DRUG_NAME_ALIASES resolves to its
   drug id.
5. Anything else is "unresolved:<slug>"; the load counts these in QA. The
   fix is a synonym in ontology/drugs.csv, added on purpose.
6. A name with nothing before the parenthesis raises.
"""

import re

from kaplora.genie import values as v

REDACTED_DRUG_ID = "investigational_redacted"
UNRESOLVED_PREFIX = "unresolved:"

_NOT_ALNUM = re.compile(r"[^a-z0-9]+")


def _key(name: str) -> str:
    """Comparison form: lower case, letters and digits only."""
    return _NOT_ALNUM.sub("", name.lower())


_REDACTED_KEY = _key(v.INVESTIGATIONAL_DRUG)
_ALIASES = {_key(name): drug_id for name, drug_id in v.DRUG_NAME_ALIASES.items()}


def build_index(drug_rows: list[dict[str, str]]) -> dict[str, str]:
    """Comparison form of every preferred name and synonym -> drug_id.

    Rows are ontology/drugs.csv rows (drug_id, preferred_name, synonyms with
    "|" between entries). Two different drugs sharing a name raises.
    """
    index: dict[str, str] = {}
    for row in drug_rows:
        drug_id = row["drug_id"]
        names = [row["preferred_name"], *row.get("synonyms", "").split("|")]
        for name in names:
            key = _key(name)
            if not key:
                continue
            if index.setdefault(key, drug_id) != drug_id:
                raise ValueError(f"drug name {key!r} belongs to both {index[key]!r} and {drug_id!r}")
    return index


def resolve(source_name: str, index: dict[str, str]) -> str:
    """Ontology drug_id for one GENIE drug cell, or 'unresolved:<slug>'."""
    head = source_name.split("(", 1)[0].strip()
    key = _key(head)
    if not key:
        raise ValueError(f"drug name is blank: {source_name!r}")
    if key == _REDACTED_KEY:
        return REDACTED_DRUG_ID
    if key in index:
        return index[key]
    if key in _ALIASES:
        return _ALIASES[key]
    slug = _NOT_ALNUM.sub("_", head.lower()).strip("_")
    return UNRESOLVED_PREFIX + slug
