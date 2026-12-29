"""Locate printed references within the linked Internet Archive and ETANA copies."""
import argparse
import collections
import gzip
import json
import re
from pathlib import Path

from literature import artifacts
from literature_articles import article_rows
from literature_ct import ct_plate, ct_rows
from literature_hlc import hlc_entries, hlc_rows
from literature_labels import inventory_page, reviewed_labels, reviewed_rows
from literature_pinches import (comparative_rows, comparisons, introduction_rows, introductions,
                                name_index, pinches_entries, pinches_rows)
from literature_tut import TUT, edition, tut_rows


def locators(publication_id, reference):
    """Raw page pointers for inspection. Use build for full identity checks."""
    if publication_id == TUT:
        for copy in edition()[1].get(reference, ()):
            status = "candidate" if reference == "118" else "asserted"
            yield "", int(copy["scan_index"]), "page", int(copy["printed_page"]), status
    elif publication_id == 17906 and (match := re.fullmatch(r"(\d+)(?: \+ (\d+))?", reference)):
        entries = [int(x) for x in match.groups() if x]
        pages = {inventory_page(ref)
                 for ref in entries if 617 <= ref <= 1038}
        for index in sorted(pages):
            yield "II/1", index, "entry", index - 9, "asserted"


def build(cdli):
    entries = pinches_entries()
    prefaces = introductions(entries)
    index_entries = name_index(entries)
    notes = comparisons()
    labels = reviewed_labels()
    haverford = hlc_entries()
    rows = []
    for artifact in artifacts(cdli):
        rows.extend(tut_rows(artifact))
        rows.extend(hlc_rows(artifact, haverford))
        rows.extend(reviewed_rows(artifact, labels))
        rows.extend(pinches_rows(artifact, entries, index_entries))
        rows.extend(introduction_rows(artifact, prefaces))
        rows.extend(comparative_rows(artifact, notes))
        rows.extend(article_rows(artifact))
        rows.extend(ct_rows(artifact))
    return sorted(rows, key=lambda row: (row["source_id"], row["publication_id"], row["url"], row["reference"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, required=True)
    parser.add_argument("--cache", type=Path, help="accepted for compatibility, no scans required for replay")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = build(args.cdli)
    with args.output.open("wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as out:
        for row in rows:
            out.write(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
    print(len(rows), len({r["source_id"] for r in rows}))
    print(collections.Counter((r["publication_id"], r["status"]) for r in rows))


if __name__ == "__main__":
    main()
