"""Per-patient line reconciliation listing, for reading a sample by hand.

Reads GENIE-shaped files (no database), builds lines as the loader does and
writes one CSV row per regimen: where it landed in our lines and why
(docs/line-rule-validation.md). The output names record ids, so it goes
only under the repository's data/ folder, which git ignores: GENIE records
are not redistributed. Drug names resolve against ontology/drugs.csv.

Run from pipeline/:
    uv run python -m kaplora.genie.line_listing                 (synthetic files)
    uv run python -m kaplora.genie.line_listing --dir D --out ../data/<release>_lines.csv
"""

import argparse
import csv
import logging
from pathlib import Path

from kaplora.genie import drugs
from kaplora.genie.line_reconciliation import reconcile, regimen_days
from kaplora.genie.read import read_cohort
from kaplora.genie.synthetic import DEFAULT_OUT_DIR
from kaplora.genie.transform import Loaded, transform_patient
from kaplora.lines_build import build_lines
from kaplora.ontology.load import DEFAULT_ONTOLOGY_DIR, read_rows

log = logging.getLogger(__name__)

DATA_DIR = DEFAULT_OUT_DIR.parent  # the repository's gitignored data/ folder
COLUMNS = ("record_id", "regimen_id", "start_day", "end_day", "line_no", "placement")


def listing_rows(data_dir: Path) -> list[dict[str, object]]:
    """One row per regimen of every loaded patient, in file and start order."""
    index = drugs.build_index(read_rows(DEFAULT_ONTOLOGY_DIR / "drugs.csv"))
    rows = []
    for patient_rows in read_cohort(data_dir)[0]:
        p = transform_patient(patient_rows, index)
        if not isinstance(p, Loaded):
            continue
        lines = [b.line for b in build_lines(p.events, p.advanced_disease_day, p.death_day, p.censor_day)]
        days = regimen_days(p.events)
        placements, _ = reconcile(p.events, lines)
        rows += [{"record_id": p.record_id, "regimen_id": x.regimen_id,
                  "start_day": days[x.regimen_id][0], "end_day": days[x.regimen_id][1],
                  "line_no": x.line_no, "placement": x.placement} for x in placements]
    return rows


def write_listing(data_dir: Path, out: Path) -> int:
    """Write the listing to out, which must be inside data/; return the row count."""
    if not out.resolve().is_relative_to(DATA_DIR.resolve()):
        raise ValueError(f"the listing names record ids: write it under {DATA_DIR}, not {out}")
    rows = listing_rows(data_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the per-patient line reconciliation listing.")
    parser.add_argument("--dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--out", type=Path, default=DATA_DIR / "line_reconciliation.csv")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    log.info("wrote %d regimens to %s", write_listing(args.dir, args.out), args.out)


if __name__ == "__main__":
    main()
