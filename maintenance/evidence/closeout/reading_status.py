"""Count old reading bindings that still identify selected versions."""
import csv
import json
from pathlib import Path
import sys

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))  # Load the specified checkout.
from maintenance import interventions, provenance  # noqa: E402
from maintenance.storage import require, rows  # noqa: E402

EVIDENCE = ROOT / "maintenance/evidence"
INSPECTIONS = EVIDENCE / "inspections"


def bindings():
    for name in ("sample", "holdout", "followups"):
        with (INSPECTIONS / f"{name}.csv").open(encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                if name == "sample" and row["draw"] != "reading":
                    continue
                yield name, row["source_id"], row["version_hash"]
    notes = interventions._assessments((EVIDENCE / "interventions.jsonl").read_bytes())
    for row in notes:
        yield "interventions", row["source_id"], row["effective"]
    with Path(__file__).with_name("controls.jsonl").open(encoding="utf-8") as stream:
        for row in map(json.loads, stream):
            yield "controls", row["source_id"], row["version_hash"]


def status(sources):
    samples = list(bindings())
    wanted = {sid for _, sid, _ in samples}
    chains = {}
    for row in sources:
        sid = row["source_id"]
        if sid not in wanted:
            continue
        steps = row["ledger"].get("maintenance", {}).get("steps", [])
        chain = [provenance.baseline_source(row)["current_version_hash"],
                 *(step["version_hash"] for step in steps)]
        require(chain[-1] == row["current_version_hash"], f"{sid}: wrong head")
        chains[sid] = chain
    counts = {}
    for name, sid, version in samples:
        chain = chains[sid]
        require(version in chain, f"{sid}: unavailable reading version")
        stats = counts.setdefault(name, dict(current=0, historical=0))
        stats["current" if version == chain[-1] else "historical"] += 1
    return counts


if __name__ == "__main__":
    print(json.dumps(status(rows(ROOT, "sources")), indent=2))
