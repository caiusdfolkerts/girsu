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

# The source itself marks a text-bearing surface. Three unsubmitted attempts
# left its V1 kind null. Preserve those exact attempts in the version chain.
SURFACES = {
    "P226953": (3, None),
    "P226956": (3, None),
    "P226980": (18, None),
    "P235689": (3, None),
    "P432365": (3, "2024ab1f576f119d9b04ef8803e4b25cc1e38af9a2d414150f47978d1e5faca1"),
    "P472746": (3, "71bd031ff33c4c55ef2bd0e94c844cf7eb286a140568344f479475bf42117eb6"),
    "P498052": (3, "26fd8e94c8da63a6a569331f24ace86c3ca1f9c8f9380e21721d45aa4ff4804c"),
}


def first_selection(observation, doc, original):
    """Constrain new selections without changing historical workflow states."""
    sid = observation["source_id"]
    _require(doc["source_id"] == sid and hashlib.sha256(original).hexdigest()
             == observation["original_sha256"], sid, "first selection witness mismatch")
    if observation["scope"] == "research":
        return
    _require(observation["scope"] == "blocked" and sid in SURFACES,
             sid, "outside selection scope")
    line, predecessor = SURFACES[sid]
    lines = original.decode().splitlines()
    _require(len(lines) > line and lines[line - 1].startswith("@object ") and
             lines[line].startswith("@surface ") and
             doc["coverage"]["status"] == "complete" and
             (doc["supersedes"] or {}).get("sha256") == predecessor,
             sid, "missing inscription evidence or predecessor")
    if sid == "P235689":
        # The photo is incomplete. The ATF itself supplies all eleven lines.
        _require([s.partition(".")[0] for s in lines[4:15]] == list(map(str, range(1, 12)))
                 and len(lines) > 15 and lines[15].strip() == "$ (only ll. 4-7 visible in photo)"
                 and any(span == {"line": 16, "token_start": 0, "token_end": 7}
                         for entry in doc["evidence"] for span in entry["spans"]),
                 sid, "missing inscription or photo limitation")
    _require(any(part["kind"] == "block" and any(
        r["start"] <= line and line + 1 < r["end"] for r in part["line_ranges"]
    ) for part in doc["parts"]), sid, "missing physical surface")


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
