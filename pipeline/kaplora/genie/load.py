"""Cohort ETL: GENIE-shaped CSV files -> datasets, patients, events, lines,
decision_points.

Deterministic, no LLM (docs/ingestion.md). Steps: read the files, transform
each patient, build lines, outcomes and decision points, build the QA
report, write.

- One load is one `datasets` row carrying every rule version, the current
  ontology version and the QA report. Everything else cites its dataset_id.
- Drug names resolve against the `drugs` table, so the ontology version
  recorded is the one used. Load the ontology first.
- A load is immutable. Loading the same source, release and rule versions
  again is refused. The synthetic source is the exception: it keeps one load
  per release, and a new one deletes the earlier, whatever its rule versions.
- `events.provenance` is 'synthetic' for the synthetic source and left NULL
  otherwise, until columns.py carries a registry/curated tag per column.
- lines.stop_reason is inferred (rules/stop_reason.py); NULL = not recorded.
- Genomic samples no panel-test row names are not loaded; the reader's
  issues for them go into the QA report with the patients' issues.
- `panels` holds the coverage of each panel used by a loaded genomic event,
  not every panel in the coverage file (which lists all of GENIE's).

Run from pipeline/:
    uv run python -m kaplora.genie.load                      (synthetic files)
    uv run python -m kaplora.genie.load --dir D --source genie_bpc --release brca_v1.0_public
"""

import argparse
import logging
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from kaplora import diseases
from kaplora.decision_points import DECISION_POINT_RULE_VERSION, DecisionPoint, build_decision_points
from kaplora.genie import drugs
from kaplora.genie.qa import build_qa_report
from kaplora.genie.panels import off_panel_issues
from kaplora.genie.read import read_cohort, read_panel_genes
from kaplora.genie.synthetic import DEFAULT_OUT_DIR
from kaplora.genie.transform import Loaded, transform_patient
from kaplora.lines_build import DEFINITIONS, BuiltLine, build_lines
from kaplora.ontology.classes import classes_by_drug
from kaplora.ontology.load import database_url
from kaplora.rules.alterations import ALTERATION_RULE_VERSION
from kaplora.rules.endpoints import ENDPOINT_RULE_VERSION
from kaplora.rules.lines import LINE_RULE_VERSION
from kaplora.rules.marker_slope import MARKER_SLOPE_RULE_VERSION
from kaplora.rules.stop_reason import STOP_REASON_RULE_VERSION

log = logging.getLogger(__name__)

SYNTHETIC_SOURCE = "synthetic_genie"

_OUTCOME_COLUMNS = ", ".join(f"{name}_days, {name}_event" for name in DEFINITIONS)


def rule_versions(disease: str) -> dict[str, str]:
    module = diseases.get(disease)
    return {
        "lines": LINE_RULE_VERSION,
        "endpoints": ENDPOINT_RULE_VERSION,
        "subtype": module.SUBTYPE_RULE_VERSION,
        "advanced_disease": module.ADVANCED_DISEASE_RULE_VERSION,
        "decision_points": DECISION_POINT_RULE_VERSION,
        "marker_slope": MARKER_SLOPE_RULE_VERSION,
        "stop_reason": STOP_REASON_RULE_VERSION,
        "alterations": ALTERATION_RULE_VERSION,
        **getattr(module, "FEATURE_RULE_VERSIONS", {}),
    }


def _drug_index(conn: psycopg.Connection) -> dict[str, str]:
    rows = conn.execute("SELECT drug_id, preferred_name, synonyms FROM drugs").fetchall()
    if not rows:
        raise ValueError("the drugs table is empty: load the ontology first")
    return drugs.build_index(
        [{"drug_id": d, "preferred_name": name, "synonyms": "|".join(syn)} for d, name, syn in rows]
    )


def _ontology_version(conn: psycopg.Connection) -> str:
    row = conn.execute("SELECT version FROM ontology_versions WHERE is_current").fetchone()
    if row is None:
        raise ValueError("no current ontology version: load the ontology first")
    return row[0]


def _clear_earlier_load(conn: psycopg.Connection, source: str, release: str, rules: dict) -> None:
    if source == SYNTHETIC_SOURCE:
        conn.execute(  # cascades to patients, events, lines, decision_points
            "DELETE FROM datasets WHERE source = %s AND release = %s", (source, release))
        return
    row = conn.execute(
        "SELECT dataset_id FROM datasets WHERE source = %s AND release = %s AND rule_versions = %s",
        (source, release, Jsonb(rules)),
    ).fetchone()
    if row is not None:
        raise ValueError(
            f"{source} {release} is already loaded with these rule versions "
            f"(dataset_id {row[0]}); a load is never overwritten"
        )


def _classes_of(drug_ids: list[str], classes: dict[str, list[str]]) -> list[str]:
    return sorted({c for d in drug_ids for c in classes.get(d, [])})


def _point_params(dataset_id: int, record_id: str, p: DecisionPoint) -> tuple:
    return (dataset_id, record_id, p.line_no, p.as_of_day, p.days_since_advanced,
            p.prior_drug_ids, p.prior_class_ids, p.progressed_on_classes,
            Jsonb(p.exposures_by_class), p.prior_line_pfs_days, Jsonb(p.subtype),
            Jsonb(p.disease_features), Jsonb(p.biomarkers_known), Jsonb(p.genomic_known),
            p.met_sites, p.visceral, p.tm_slope_90d, p.treated_with_drug_ids,
            p.outcome_days, p.outcome_event)


def _line_params(dataset_id: int, record_id: str, built: BuiltLine, classes: dict) -> tuple:
    line = built.line
    outcomes = []
    for name in DEFINITIONS:
        outcome = built.outcomes.get(name)
        outcomes += [None, None] if outcome is None else [outcome.days, outcome.event]
    return (dataset_id, record_id, line.line_no, line.setting, line.start_day, line.end_day,
            line.drug_ids, _classes_of(line.drug_ids, classes), line.regimen_ids,
            *outcomes, built.next_line_start_day, built.stop_reason)


def load(
    conn: psycopg.Connection, data_dir: Path, source: str, release: str, disease: str = "breast"
) -> int:
    """Load one release; return its dataset_id. Does NOT commit: the caller
    commits, so a load is all or nothing."""
    index = _drug_index(conn)
    patient_rows, read_issues = read_cohort(data_dir)
    genes_by_panel = read_panel_genes(data_dir)
    results = [transform_patient(rows, index, disease) for rows in patient_rows]
    loaded = [r for r in results if isinstance(r, Loaded)]
    events = [e for p in loaded for e in p.events]
    used_panels = sorted({e.attributes["panel"] for e in events if e.event_type == "genomic"})
    panel_rows = [(panel, sorted(genes_by_panel[panel])) for panel in used_panels if panel in genes_by_panel]
    lines = {
        p.record_id: build_lines(p.events, p.advanced_disease_day, p.death_day, p.censor_day)
        for p in loaded
    }
    classes = classes_by_drug(conn.execute("SELECT from_id, to_id, relation FROM edges").fetchall())
    module = diseases.get(disease)
    hooks = (getattr(module, "decision_features", None), getattr(module, "TUMOR_MARKERS", ()),
             getattr(module, "decision_subtype", None))
    points = {
        p.record_id: build_decision_points(
            p.events, lines[p.record_id], p.advanced_disease_day, p.subtype, classes,
            module.VISCERAL_SITES, *hooks, p.sex, p.age_dx_days)
        for p in loaded
    }
    report = build_qa_report(
        results, lines, points, read_issues + off_panel_issues(events, genes_by_panel), len(panel_rows))
    rules = rule_versions(disease)
    provenance = "synthetic" if source == SYNTHETIC_SOURCE else None

    _clear_earlier_load(conn, source, release, rules)
    (dataset_id,) = conn.execute(
        "INSERT INTO datasets (source, release, rule_versions, ontology_version, qa_report)"
        " VALUES (%s, %s, %s, %s, %s) RETURNING dataset_id",
        (source, release, Jsonb(rules), _ontology_version(conn), Jsonb(report)),
    ).fetchone()
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO panels (dataset_id, panel_id, genes) VALUES (%s, %s, %s)",
            [(dataset_id, panel, genes) for panel, genes in panel_rows])
        cur.executemany(
            "INSERT INTO patients (dataset_id, record_id, disease, institution, birth_year, sex,"
            " age_dx, stage_dx, histology, subtype, de_novo_metastatic, advanced_disease_day,"
            " sequencing_day, death_day, censor_day)"
            f" VALUES ({', '.join(['%s'] * 15)})",
            [(dataset_id, p.record_id, p.disease, p.institution, p.birth_year, p.sex, p.age_dx,
              p.stage_dx, p.histology, Jsonb(p.subtype), p.de_novo_metastatic,
              p.advanced_disease_day, p.sequencing_day, p.death_day, p.censor_day)
             for p in loaded])
        cur.executemany(
            "INSERT INTO events (dataset_id, record_id, event_type, day, attributes, provenance)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [(dataset_id, p.record_id, e.event_type, e.day, Jsonb(e.attributes), provenance)
             for p in loaded for e in p.events])
        cur.executemany(
            "INSERT INTO lines (dataset_id, record_id, line_no, setting, start_day, end_day,"
            f" drug_ids, class_ids, regimen_ids, {_OUTCOME_COLUMNS}, next_line_start_day,"
            f" stop_reason) VALUES ({', '.join(['%s'] * 19)})",
            [_line_params(dataset_id, record_id, built, classes)
             for record_id, record_lines in lines.items() for built in record_lines])
        cur.executemany(
            "INSERT INTO decision_points (dataset_id, record_id, line_no, as_of_day,"
            " days_since_advanced, prior_drug_ids, prior_class_ids, progressed_on_classes,"
            " exposures_by_class, prior_line_pfs_days, subtype, disease_features,"
            " biomarkers_known, genomic_known, met_sites, visceral, tm_slope_90d,"
            " treated_with_drug_ids, outcome_pfs_i_or_m_days, outcome_pfs_i_or_m_event)"
            f" VALUES ({', '.join(['%s'] * 20)})",
            [_point_params(dataset_id, record_id, point)
             for record_id, record_points in points.items() for point in record_points])
    log.info("loaded %s %s as dataset_id %d: %d patients, %d skipped, %d metastatic lines",
             source, release, dataset_id, report["patients_loaded"],
             report["patients_skipped"], report["metastatic_lines"])
    return dataset_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Load GENIE-shaped CSV files into Postgres.")
    parser.add_argument("--dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--source", default=SYNTHETIC_SOURCE)
    parser.add_argument("--release", default="dev")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with psycopg.connect(database_url()) as conn:  # commits on clean exit
        load(conn, args.dir, args.source, args.release)


if __name__ == "__main__":
    main()
