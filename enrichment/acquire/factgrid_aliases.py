"""Find publication aliases that cross two different CDLI references on one P.

The same digit sequence can be a text number in one volume and a page in
another. Compare whole pairs. Do not assign a displaced alias to another P.
"""
from collections import Counter
import json
from pathlib import Path
import argparse

from ..common import ROOT, normalize, read, write


def compare(aliases, pairs, designation=""):
    """Match both parts of a literal comma-separated label, including internal commas."""
    titles = {normalize(label) for label, _ in pairs if label}
    numbers = {normalize(ref) for _, ref in pairs if ref}
    direct = {normalize(f"{label} {ref}") for label, ref in pairs}
    direct.add(normalize(designation))
    counts = Counter()
    flagged = []
    for value in aliases:
        if "," not in value:
            continue
        if normalize(value) in direct:
            counts["reported_pair"] += 1
            continue
        for i, char in enumerate(value):
            if char != ",":
                continue
            if normalize(value[:i]) in titles and normalize(value[i + 1:]) in numbers:
                # The two pieces are both present, but not associated with
                # each other by any citation in this source's CDLI record.
                flagged.append(value)
                counts["crossed"] += 1
                break
        else:
            counts["other"] += 1
    return flagged, counts


def audit(directory, counts):
    entries = {}
    for row in read(directory / "cdli.jsonl.gz"):
        pairs = [(p["designation"], str(p.get("reference") or "").strip())
                 for p in row.get("publications", []) if p.get("designation")]
        entries[row["source_id"]] = (pairs, row.get("designation") or "")
    for row in read(directory / "factgrid.jsonl.gz"):
        pid = row["source_id"]
        if pid not in entries:
            continue
        pairs, designation = entries[pid]
        aliases = row["details"].get("aliases", [])
        crossed, totals = compare(aliases, pairs, designation)
        counts.update(totals)
        if not crossed:
            continue
        yield {
            "source": "factgrid_aliases", "source_id": pid, "url": row["url"],
            "status": "asserted", "scope": "review",
            "basis": "FactGrid aliases compared with CDLI publication and locator pairs on this P",
            "details": {"cdli_pairs": [[name, ref] for name, ref in pairs]},
            "issues": [{"kind": "factgrid_crossed_aliases", "values": crossed,
                        "detail": "Both the publication and the locator appear on this record, "
                                  "but CDLI pairs the locator with a different publication."}],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    counts = Counter()
    rows = write(args.evidence / "factgrid_aliases.jsonl.gz", audit(args.evidence, counts))
    counts["flagged_entities"] = rows
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
