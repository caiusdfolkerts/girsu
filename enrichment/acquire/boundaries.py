"""Find competing identifiers at the edge of the corpus, never add new tablets.

Compare all P numbers on the BDTNS Ĝirsu browse pages with the registered
corpus and CDLI's linked-data inventories. Only retain item-level evidence
for competing associations or other explicit catalogue leads.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from .bdtns import inventory, museum_index, RECORD
from .bdtns_crosswalk import browse, inputs
from .cdli_targets import label_batch
from .cdli_api import CDLI
from .cdli_gaps import inspect
from .cdli_rdf import ENDPOINT
from ..common import ROOT, compact, read, write


def graph(cache, wanted, neighbours):
    cache.mkdir(parents=True, exist_ok=True)
    # Pin the list of existing results reused, even if a subsequent run has
    # more external targets. No need to re-request a whole set on each edit.
    batch_file = cache / "batches.json"
    if batch_file.exists():
        batches = json.loads(batch_file.read_bytes())
    else:
        batches = []
    scheduled = {p for batch in batches for p in batch}
    if todo := sorted(wanted - scheduled - neighbours.keys()):
        batches.append(todo)
        batch_file.write_text(json.dumps(batches) + "\n")
    data = {p:neighbours[p] for p in wanted.intersection(neighbours)}
    receipts = []
    for group in batches:
        data.update(label_batch(cache, group, receipts))
    return {p:data[p] for p in sorted(wanted)}, receipts


def select(observations):
    for bid, variants in sorted(observations.items()):
        for (pids, museum), pages in variants.items():
            if "index" in pages:
                yield bid, set(pids), museum, pages["index"]


def run(cache, linked, directory=ROOT/"evidence"):
    ids, links, oracc = inputs(directory)
    known = defaultdict(set)
    for pid in ids:
        for bid in links[pid] | oracc[pid]:
            known[bid].add(pid)
    index = museum_index(ids)
    observations, _ = browse(cache)
    outside = {p for _, pids, _, _ in select(observations) for p in pids if p not in ids}
    neighbours = json.loads((directory/"cdli_targets.json").read_bytes())["targets"]
    data, receipts = graph(linked, outside, neighbours)
    print("outside", len(outside), "with label", sum("designation" in r for r in data.values()))
    counts = Counter()
    candidates = []
    for bid, pids, museum, start in select(observations):
        inside, others = pids & ids.keys(), pids - ids.keys()
        if inside:
            group = "both" if others else "inside"
        else:
            group = "only_outside" if others else "no_p_label"
        counts[group] += 1
        if not others:
            continue
        evidence = defaultdict(list)
        for p in inside:
            evidence[p].append("co-listed")
        for p in known[bid]:
            evidence[p].append("catalogue_link")
        if len(matches := index.get(inventory(museum), [])) == 1:
            evidence[matches[0]].append("same_inventory")
        for q in sorted(others):
            for name, value in data[q].get("identifiers", {}).items():
                if name.startswith("museum/") and len(hit := index.get(inventory(value), [])) == 1:
                    evidence[hit[0]].append(q + " " + name)
        for p, basis in sorted(evidence.items()):
            candidates.append(compact(dict(pid=p, bid=bid, others=sorted(others),
                                    museum=museum, start=start, basis=basis, local=ids[p])))
    print(counts)
    return data, receipts, counts, candidates


def export(cache, linked, cdli, check, directory=ROOT/"evidence"):
    data, receipts, counts, candidates = run(cache, linked, directory)
    ids = {x["source_id"] for x in read(directory/"girsu.jsonl.gz")}
    neighbours = json.loads((directory/"cdli_targets.json").read_bytes())["targets"]
    retired, receipts_by_bid = {}, defaultdict(list)
    for bid, pids, museum, start in select(browse(cache)[0]):
        for q in sorted(pids - ids):
            receipts_by_bid[q].append((bid, museum, start))
    client = CDLI(cdli)
    for q, record in data.items():
        exists = (cdli/f"gap-{q}.json").exists()
        if exists or (check and "designation" not in record and q not in neighbours):
            response = inspect(client, q)
            print(q, response.get("status"), response.get("target"), flush=True)
            record["record_check"] = response
            if (pid := response.get("target")) in ids:
                retired[q] = pid
                for bid, museum, start in receipts_by_bid[q]:
                    if not any(row["bid"] == bid and row["pid"] == pid for row in candidates):
                        candidates.append(dict(pid=pid, bid=bid, others=[q], start=start, museum=museum,
                                               basis=["CDLI redirect into corpus"]))
    scope = {q for c in candidates for q in c["others"]}
    def evidence(c):
        bid, pid = c["bid"], c["pid"]
        rows = [q for q in c["others"] if retired.get(q) == pid]
        status = "asserted" if "co-listed" in c["basis"] or rows else "candidate"
        # A redirect is positive evidence for the CDLI number change. The
        # corresponding BDTNS association remains a distinct assertion.
        return compact(dict(source="bdtns_boundary", source_id=pid, status=status,
            basis="BDTNS Ĝirsu browse page compared with Girsu and the CDLI linked-data graph",
            url=RECORD+bid, identifiers=[dict(scheme="bdtns", value=bid, url=RECORD+bid,
                status="asserted" if rows else "candidate")],
            relations=[dict(kind="bdtns_alternative_p_number", target=q, identity_merge=False,
                            status="asserted" if q in rows else "candidate", bid=bid)
                       for q in c["others"]],
            details=compact(dict(scope="cross_check", browse_start=c["start"],
                museum=c.get("museum"), inventory_in_girsu=c.get("local"),
                match_basis=c["basis"], redirected=rows)),
            issues=[] if rows else [dict(kind="alternative_bdtns_p_number", value=bid,
                                          targets=c["others"])]))
    records = sorted(map(evidence, candidates), key=lambda r:(r["source_id"], r["url"]))
    n = write(directory/"bdtns_boundary.jsonl.gz", records)
    info = dict(endpoint=ENDPOINT, requests=receipts, browse=counts,
                outside_numbers=len(data), with_label=sum("designation" in r for r in data.values()),
                without_label={p:r.get("record_check") for p,r in data.items() if "designation" not in r},
                redirects_to_corpus=retired, retained={p:data[p] for p in sorted(scope)})
    (directory/"bdtns_boundary.json").write_text(json.dumps(info, ensure_ascii=False,
                                              sort_keys=True, indent=2)+"\n")
    print(n, "candidate or co-listed records,", len(retired), "redirects into the corpus")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--linked", type=Path, required=True)
    parser.add_argument("--cdli", type=Path, required=True)
    parser.add_argument("--check-missing", action="store_true")
    args = parser.parse_args()
    export(args.cache, args.linked, args.cdli, args.check_missing)
