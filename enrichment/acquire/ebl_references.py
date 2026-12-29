"""Independent eBL traditional-reference to museum-number concordance."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote

from . import afo, ebl
from .ebl_index import Reader
from ..common import ROOT, compact, encode, read, write


def reference_hit(pid, key, label, work, labels, keys, marks, public, explicit, verified):
    issues = []
    matches = verified.get(key, set())
    form = ebl.museum_key(marks[pid])
    status, basis = "asserted", "Unique traditional reference shared by CDLI and eBL"
    if len(labels) != 1 or len(keys) != 1:
        issues.append(dict(kind="ebl_multiple_traditional_references", records=sorted(labels),
                           keys=sorted(keys), value=label))
        status = "candidate"
    elif matches and matches != {pid}:
        issues.append(dict(kind="ebl_cited_identifier_conflict", value=key, direct=sorted(matches)))
        status = "candidate"
    elif key in explicit and set(explicit[key]) != {pid}:
        issues.append(dict(kind="ebl_already_linked_elsewhere", value=key, records=sorted(explicit[key])))
        status = "candidate"
    elif matches == {pid} or (form == key and key in public):
        status = "confirmed"
        basis = ("Traditional reference and reciprocal eBL P number" if matches else
                 "Traditional reference plus exact public eBL museum number")
    elif key not in public or (form and form != key):
        status = "candidate"
        issues.append(dict(kind="ebl_traditional_reference_review", value=key, inventory=marks[pid]))
    elif marks[pid] and (m := re.fullmatch(r"Ist L 0*(\d+)", marks[pid])):
        if key == "L." + m[1]:
            basis = "Traditional reference and matching L number, Istanbul prefix absent at eBL"
        else:
            status = "candidate"
            issues.append(dict(kind="ebl_traditional_reference_review", value=key, inventory=marks[pid]))
    url = ebl.LANDING + quote(key, safe="")
    return compact(dict(source="ebl_references", source_id=pid, url=url, status=status, basis=basis,
        identifiers=[dict(scheme="ebl", value=key, url=url)],
        publications=[dict(key=work["work"], type="traditional_reference", designation=label, url=url,
                           key_basis="CDLI designation and matching text number")],
        issues=issues, details=dict(ebl_key=key, public_inventory=key in public,
                                    matched_to=work, traditional_reference=label)))


def build(cache, folder, fetch=False):
    terms, linked = afo.queries(read(folder/"cdli.jsonl.gz"))
    needed = {k for k, entries in terms.items() if any("work" in i for i in entries.values())}
    path = cache / "afo/fragments"
    if fetch:
        afo.retrieve(path, needed, "fragments", Reader())
    receipts, attempted = [], set()
    mapping = defaultdict(set)
    for receipt, rows in afo.batches(path):
        queries = receipt.pop("queries")
        attempted.update(queries)
        for row in rows:
            text = row["traditionalReference"]
            if text not in queries:
                raise ValueError(f"Nonliteral traditional reference {text!r}")
            mapping[text].update(row["fragmentNumbers"])
        receipts.append(dict(receipt, count=len(queries), returned=len(rows),
                             queries_sha256=hashlib.sha256(encode(queries)).hexdigest()))
    public = set(ebl.loads((cache / "all").read_bytes()))
    marks = {r["source_id"]:r.get("object", {}).get("museum_no", "") for r in read(folder/"cdli.jsonl.gz")}
    direct = defaultdict(set)
    for row in read(folder/"ebl.jsonl.gz"):
        for i in row.get("identifiers", []):
            if i.get("scheme") == "ebl" and i.get("status") == "confirmed":
                direct[i["value"]].add(row["source_id"])
    rows, priority = [], set()
    for label in sorted(needed & mapping.keys()):
        labels, keys = terms[label], mapping[label]
        for pid, work in sorted(labels.items()):
            if "work" not in work:
                continue
            for key in sorted(keys):
                rows.append(reference_hit(pid, key, label, work, labels, keys, marks, public, linked, direct))
                if key in public and key not in direct:
                    priority.add((pid, key))
    metadata = dict(requested=len(needed), searched=len(needed & attempted),
                    labels=len(needed & mapping.keys()), receipts=receipts,
                    objects=len({x["source_id"] for x in rows}))
    (folder / "ebl_references.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    (cache / "priority-references.tsv").write_text("".join(
        f"{pid}\t{key}\n" for pid,key in sorted(priority)))
    print(write(folder/"ebl_references.jsonl.gz", sorted(rows, key=lambda x:(x["source_id"], encode(x)))),
          metadata["objects"], Counter(x["status"] for x in rows), len(priority))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    build(args.cache, ROOT/"evidence", args.fetch)
