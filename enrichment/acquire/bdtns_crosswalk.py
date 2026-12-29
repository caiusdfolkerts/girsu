"""Independent BDTNS browse evidence and explicit direct-page mismatches.

A browse row contains P labels from either CDLI or ePSD2, so the browse
cannot by itself certify a reciprocal CDLI link. Keep numbers as strings.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import re
import sqlite3
import zlib

from .bdtns import RECORD, inventory, museum_index
from ..common import ROOT, compact, read, sha, write


def inputs(folder):
    ids, links, oracc = {}, defaultdict(set), defaultdict(set)
    for row in read(folder/"cdli.jsonl.gz"):
        pid = row["source_id"]
        ids[pid] = row["object"].get("museum_no", "")
        for i in row["identifiers"]:
            if i["scheme"] == "bdtns" and re.fullmatch(r"\d{6}", i["value"]):
                links[pid].add(i["value"])
    for row in read(folder/"oracc.jsonl.gz"):
        oracc[row["source_id"]].update(i["value"] for i in row.get("identifiers", ())
                                      if i["scheme"] == "bdtns")
    return ids, links, oracc


def browse(cache):
    observations = defaultdict(dict)
    metadata = {}
    for kind in ("index", "reverse"):
        pages, seen = [], set()
        total = None
        for path in sorted((cache/kind).glob("page-*.json.gz")):
            start, end, size, rows = json.loads(gzip.decompress(path.read_bytes()))
            if total is None:
                total = size
            if (size != total or start != len(pages)*100+1 or end != min(start+99, size)
                    or (kind == "index" and len(rows) != end-start+1)):
                raise ValueError(f"Inconsistent BDTNS page {path}")
            date = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat()
            pages.append(dict(start=start, end=end, count=len(rows), cache_date=date, sha256=sha(path)))
            for bid, pids, museum in rows:
                if not re.fullmatch("[0-9]{6}", bid) or bid in seen:
                    raise ValueError(f"Invalid BDTNS identifier or duplicate {bid}")
                seen.add(bid)
                key = (tuple(pids), museum)
                observations[bid].setdefault(key, {})[kind] = start
        metadata[kind] = dict(pages=pages, total=total, scanned=pages[-1]["end"] if pages else 0,
                              retained=len(seen))
    return observations, metadata


def page_headers(cache):
    """Check response labels before treating any requested number as resolved."""
    path = cache/"bdtns.sqlite"
    if not path.exists():
        return {}
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        bad = {}
        for bid, fetched, digest, body in db.execute("SELECT bid,fetched,digest,body FROM pages ORDER BY bid"):
            header = zlib.decompressobj().decompress(body, 64)
            if not header.startswith(f"BDTNS {bid} ".encode()):
                number = re.match(rb"BDTNS (\d{6})\b", header)
                bad[bid] = compact(dict(requested=bid, received=number[1].decode() if number else None,
                                        url=RECORD+bid, fetched=fetched, sha256=digest))
        return bad


def crosswalk(ids, links, oracc, observations, bad):
    museums = museum_index(ids)
    reported = set()
    for bid, variants in sorted(observations.items()):
        for (pids, museum), pages in variants.items():
            possibles = museums.get(inventory(museum), [])
            candidates = set(pids) & ids.keys()
            if not pids and len(possibles) == 1:
                candidates.add(possibles[0])
            for pid in sorted(candidates):
                issues = []
                if not pids:
                    status, basis = "candidate", "Unique inventory match without a browse P number"
                elif len(pids) != 1 or len(variants) != 1:
                    status, basis = "candidate", "Multiple browse references or variants"
                    issues.append(dict(kind="bdtns_index_ambiguity", value=bid, records=pids))
                elif possibles == [pid]:
                    status, basis = "confirmed", "BDTNS P label and matching unique inventory"
                else:
                    status, basis = "asserted", "Single P label in the BDTNS result"
                if pids and links[pid] and bid not in links[pid]:
                    issues.append(dict(kind="bdtns_index_alternative", value=bid, cdli=sorted(links[pid]),
                                       oracc=sorted(oracc[pid])))
                if bid in bad:
                    status = "candidate"
                    issues.append(dict(kind="bdtns_response_mismatch", **bad[bid]))
                    reported.add((pid, bid))
                yield compact(dict(source="bdtns_index", source_id=pid, url=RECORD+bid, status=status,
                    basis=basis, identifiers=[dict(scheme="bdtns", value=bid, url=RECORD+bid)],
                    object=compact(dict(museum_no=museum)), issues=issues,
                    details=compact(dict(page_start=pages, p_labels=pids, ePSD2_agrees=bid in oracc[pid],
                                         cdli_agrees=bid in links[pid]))))
    for pid in sorted(ids):
        for bid in sorted((links[pid] | oracc[pid]) & bad.keys()):
            if (pid, bid) not in reported:
                yield dict(source="bdtns_index", source_id=pid, url=RECORD+bid, status="unresolved",
                           basis="Direct response header does not match the requested number",
                           issues=[dict(kind="bdtns_response_mismatch", **bad[bid])])


def build(cache, folder):
    ids, links, oracc = inputs(folder)
    observed, manifest = browse(cache)
    bad = page_headers(cache)
    manifest["mismatched_responses"] = bad
    path = folder / "bdtns_index.jsonl.gz"
    write(path, crosswalk(ids, links, oracc, observed, bad))
    manifest["provenance_search"] = "Ĝirsu"
    manifest["other_search"] = "all proveniences, retained candidates only"
    (folder/"bdtns_index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2,
                                                      sort_keys=True) + "\n")
    print(Counter(r["status"] for r in read(path)), len(bad), "response mismatches")
    print(Counter(i["kind"] for r in read(path) for i in r.get("issues", [])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    build(parser.parse_args().cache, ROOT/"evidence")
