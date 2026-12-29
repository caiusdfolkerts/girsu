"""Connect CDLI publication records to works cited by other catalogues.

No requests. A match concerns a work. It does not assert that CDLI attaches
any particular tablet to it. Recheck both descriptions on each replay.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re

from ..common import ROOT, encode, read, sha, write
from ..publications import WORK_TABLES, work_key
from .cdli_works import normalize, publication_pages

TABLE = Path(__file__).with_suffix(".tsv")
TYPES = {"same_work", "same_work_year_conflict", "same_work_authorship_conflict",
         "same_work_pages_conflict", "same_work_journal_conflict", "has_part", "part_of", "uncertain"}
FIELDS = ("title", "authors", "editors", "year", "citation", "journal", "volume",
          "book_title", "pages", "publisher", "series", "doi", "bibtexkey")


def fingerprint(doc):
    """Include the CDLI work heading, which can distinguish two numbered parts.

    Ignore individual tablet associations, retrieval dates and URL templates.
    """
    fields = {k: doc[k] for k in FIELDS if doc.get(k)}
    if doc.get("publication_id") and doc.get("designation"):
        fields["designation"] = doc["designation"]
    if fields:
        return hashlib.sha256(encode(fields)).hexdigest()


def native(folder, keys):
    """Anchor a review to a native work or a specific bibliographic observation."""
    matches = defaultdict(set)
    for name in ("bdtns_works", "cdli_works", "afo_articles"):
        path = folder / (name + ".jsonl.gz")
        if path.is_file():
            for doc in read(path):
                if doc["key"] in keys and (digest := fingerprint(doc)):
                    matches[doc["key"]].add(digest)
    remaining = keys - matches.keys()
    if remaining:
        for path in sorted(folder.glob("*.jsonl.gz")):
            if path.name.removesuffix(".jsonl.gz") in WORK_TABLES:
                continue
            with gzip.open(path) as src:
                for line in src:
                    if b'"publications"' not in line:
                        continue
                    for pub in json.loads(line).get("publications", ()):
                        key = work_key(pub)
                        if key in remaining and (digest := fingerprint(pub)):
                            matches[key].add(digest)
    return matches


def concordance(rules, anchors, docs, primary, linked):
    """A bibliographic index can contain two records for one edition, or its parts."""
    seen, edges, reviews = set(), [], []
    for r in rules:
        key, number, relation = r["key"], r["publication_id"], r["relation"]
        target = "cdli:" + number
        if (not re.fullmatch(r"[1-9]\d*", number) or key == target or (key, target) in seen
                or relation not in TYPES or not r["basis"].strip()):
            raise ValueError(f"Check work pair {key}, {target}")
        seen.add((key, target))
        if (key, target) in linked or (target, key) in linked:
            raise ValueError(f"Pair already in the primary concordance: {key}, {target}")
        if r["native_sha256"] not in anchors.get(key, ()):
            reason = "changed or missing cited work"
        elif not docs.get(target) or fingerprint(docs[target]) != r["cdli_sha256"]:
            reason = "changed or missing CDLI description"
        else:
            uncertain = relation == "uncertain"
            edges.append(dict(key=key, target=target,
                              relation="possible_match" if uncertain else relation,
                              status="candidate" if uncertain else "asserted",
                              method="cdli_pair" if target in primary else "cdli_index",
                              basis=r["basis"]))
            continue
        reviews.append(dict(key=key, target=target, reason=reason))
    return sorted(edges, key=lambda x: (x["key"], x["target"])), reviews


def build(folder, cache=None, table=TABLE):
    with table.open(encoding="utf-8", newline="") as src:
        rules = list(csv.DictReader(src, delimiter="\t"))
    wanted = {"cdli:" + r["publication_id"] for r in rules}
    primary = {r["key"]: r for r in read(folder/"cdli_works.jsonl.gz")}
    linked = {(r["key"], r["target"]) for r in read(folder/"work_links.jsonl.gz")}
    anchors = native(folder, {r["key"] for r in rules})
    extra = folder / "cdli_bibliography.jsonl.gz"
    if cache:
        docs = {}
        for raw in publication_pages(cache):
            key = "cdli:" + str(raw["id"])
            if key in wanted and key not in primary:
                doc = normalize(raw, {})
                if key in docs and docs[key] != doc:
                    raise ValueError(f"Conflicting publication records for {key}")
                docs[key] = doc
    else:
        docs = {r["key"]: r for r in read(extra)}
    # Native records may contain evidence from the artifact API or RDF alone.
    # Always check the description actually used in the catalogue.
    docs.update({k: r for k, r in primary.items() if k in wanted})
    for key in wanted.intersection(docs) - primary.keys():
        anchors[key].add(fingerprint(docs[key]))
    edges, reviews = concordance(rules, anchors, docs, primary, linked)
    # A comparison between two supplemental descriptions is relevant
    # only while the host publication remains linked to the catalogue.
    attached = {r["target"] for r in edges if r["key"] not in wanted or r["key"] in primary}
    keep = []
    for r in edges:
        if r["key"] in wanted and r["key"] not in primary and r["key"] not in attached:
            reviews.append(dict(key=r["key"], target=r["target"], reason="parent record unlinked"))
        else:
            keep.append(r)
    edges = keep
    supplemental = {r["target"] for r in edges} - primary.keys()
    accepted = {r["target"] for r in edges if r["status"] == "asserted"}
    for key in supplemental - accepted:
        docs[key]["status"] = "candidate"
    write(extra, (docs[k] for k in sorted(supplemental)))
    write(folder/"cdli_matches.jsonl.gz", edges)
    report = dict(review_sha256=sha(table), pairs=len(rules), supplemental=len(supplemental),
                  relations=dict(Counter(r["relation"] for r in edges)), review=reviews)
    (folder/"cdli_bibliography.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="directory with the complete publication index")
    parser.add_argument("--evidence", type=Path, default=ROOT/"evidence")
    args = parser.parse_args()
    build(args.evidence, args.cache)
