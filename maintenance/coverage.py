"""Reconcile the 799 baseline gaps with the shipped source and record streams.

Run from the repository root with python -m maintenance.coverage.
The evidence file preserves the baseline. This check never changes a source,
interprets a status as an acceptance, or dispatches work.
"""
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

EVIDENCE = Path(__file__).with_name("evidence") / "coverage.jsonl"
SCOPES = {"documentary": 282, "archival": 3, "alias": 1, "blocked": 161,
          "missing_evidence": 21, "research": 331}


def _require(condition, sid, detail):
    if not condition:
        raise ValueError(f"{sid}: {detail}")


def _unique(rows):
    by_id = {}
    for row in rows:
        sid = row["source_id"]
        _require(sid not in by_id, sid, "duplicate source")
        by_id[sid] = row
    return by_id


def baseline():
    """Load historical observations, including hashes for absent local versions."""
    rows = _unique(map(json.loads, EVIDENCE.read_bytes().splitlines()))
    _require(Counter(r["scope"] for r in rows.values()) == SCOPES,
             "baseline", "unexpected gap inventory")
    for sid, row in rows.items():
        local = row.get("local_state")
        if local in ("accepted", "awaiting_review", "in_review"):
            _require(re.fullmatch(r"[a-f0-9]{64}", row["local_version_sha256"])
                     and row["local_author"], sid, "missing local version binding")
            _require((local == "accepted") == (row["scope"] == "archival"),
                     sid, "archival disposition mismatch")
        if row["scope"] == "missing_evidence":
            _require(row["evidence_lines"], sid, "missing editorial locator")
    return rows


def _check_original(row, witness):
    sid = row["source_id"]
    raw = base64.b64decode(witness["original_bytes_b64"], validate=True)
    _require(hashlib.sha256(raw).hexdigest() == witness["sha256"] == row["original_sha256"],
             sid, "original witness mismatch")
    lines = raw.decode("utf-8").splitlines()
    for line in row.get("evidence_lines", []):
        _require(type(line) is int and 1 <= line <= len(lines)
                 and lines[line - 1].startswith(("$", "#")),
                 sid, "invalid editorial locator")
    if row["scope"] == "documentary":
        _require(not any(re.match(r"^\d+[a-z']*\.", line) for line in lines),
                 sid, "numbered text in documentary-only witness")


def _check_binding(row, src, record, availability, alias):
    sid, scope = row["source_id"], row["scope"]
    head = src["current_version_hash"]
    if head is None:
        _require(src["canonical_state"] == row["baseline_state"], sid,
                 "unexplained change to unselected source")
    _require((availability is not None) == (scope == "documentary"),
             sid, "availability mismatch")
    if availability is not None:
        _require(availability["current"] is True and
                 availability["availability"]["availability_class"] == row["availability_class"],
                 sid, "wrong documentary disposition")
    _require((alias is not None) == (scope == "alias"), sid, "alias mismatch")
    if alias is not None:
        _require(alias["identity_merge"] == 0 and alias["target_source_id"] == row["alias_target"]
                 and alias["original_hash"] == row["original_sha256"],
                 sid, "alias lost its documentary binding")
    if scope == "archival":
        _require(head is None and record and record["current"] is False
                 and record["version_hash"] == row["local_version_sha256"],
                 sid, "archival selection changed")
    elif head is None:
        _require(record is None, sid, "unexpected unselected record")
    else:
        _require(record and record["current"] is True and record["version_hash"] == head,
                 sid, "missing exact current record")
    if record is not None:
        payload = record["record_json"].encode("utf-8")
        document = json.loads(payload)["document"]
        _require(hashlib.sha256(payload).hexdigest() == record["version_hash"]
                 and document["source_id"] == sid
                 and document["source_version"]["sha256"] == record["original_hash"]
                 == row["original_sha256"], sid, "record or witness binding mismatch")


def reconcile(graph):
    """Report absent and recovered current selections independently of review status."""
    gaps = baseline()
    sources, registered, current = {}, set(), set()
    for src in graph.rows("sources"):
        sid = src["source_id"]
        _require(sid not in registered, sid, "duplicate source")
        registered.add(sid)
        if src["current_version_hash"] is not None:
            current.add(sid)
        if sid in gaps:
            sources[sid] = src
    _require(set(gaps) == sources.keys(), "baseline", "missing registered sources")
    _require(registered - current <= gaps.keys(), "release", "lost earlier current pointer")

    originals = _unique(r for r in graph.rows("originals")
                        if r["source_id"] in gaps and r["kind"] == "registered")
    _require(originals.keys() == gaps.keys(), "baseline", "missing registered originals")
    records, availability, aliases = (
        _unique(r for r in graph.rows(dataset) if r["source_id"] in gaps)
        for dataset in ("records", "availability", "aliases")
    )
    remaining = Counter()
    recovered = Counter()
    for sid, row in gaps.items():
        _check_original(row, originals[sid])
        _check_binding(row, sources[sid], records.get(sid), availability.get(sid), aliases.get(sid))
        destination = recovered if sid in current else remaining
        destination[row["scope"]] += 1
    return {"registered": len(registered), "current": len(current),
            "without_current": len(registered - current),
            "baseline_gaps": len(gaps), "remaining_by_scope": dict(remaining),
            "now_current_by_scope": dict(recovered)}


if __name__ == "__main__":
    from girsu import Graph
    print(json.dumps(reconcile(Graph()), indent=2, sort_keys=True))
